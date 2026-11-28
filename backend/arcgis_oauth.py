"""EEP-SEMS Stage 4: localhost-only ArcGIS OAuth + read-only incremental QC sync.

Keeps credentials/tokens in server memory. Never expose this demo server on a network.
No ArcGIS features are edited or deleted. Approved local records are never overwritten.
"""
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
import base64
import hashlib
import json
import os
import secrets
import threading
import time
import uuid

import requests
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from staging_security import STAGING_HOLD

load_dotenv(Path(__file__).with_name('.env'))
PORTAL = 'https://www.arcgis.com'
AUTHORIZE = PORTAL + '/sharing/rest/oauth2/authorize'
TOKEN_URL = PORTAL + '/sharing/rest/oauth2/token'
CALLBACK = 'http://127.0.0.1:8000/auth/arcgis/callback'
CLIENT_ID = os.getenv('ARCGIS_CLIENT_ID', '').strip()
CLIENT_SECRET = os.getenv('ARCGIS_CLIENT_SECRET', '').strip()
LAYER = os.getenv('ARCGIS_LAYER_URL', '').strip().rstrip('/')
POLL_SECONDS = max(30, int(os.getenv('ARCGIS_POLL_SECONDS', '120')))
MAX_FEATURES = max(1, min(5000, int(os.getenv('ARCGIS_MAX_FEATURES', '1000'))))

_pending = {}
_session = {}
_session_lock = threading.RLock()
_sync_lock = threading.Lock()
_wake = threading.Event()
_runtime = {'last_attempt': None, 'last_success': None, 'last_error': None,
            'last_result': None, 'running': False, 'poll_seconds': POLL_SECONDS}


def now():
    return datetime.now(timezone.utc).isoformat()


def arcgis_request(url, payload, timeout=25):
    try:
        resp = requests.post(url, data=payload, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        raise HTTPException(502, 'ArcGIS request failed; check connection and server log') from exc
    if data.get('error'):
        err = data['error']
        raise HTTPException(502, 'ArcGIS error {}: {}'.format(err.get('code'), err.get('message')))
    return data


def token():
    with _session_lock:
        val = _session.get('access_token')
        if val and time.time() < _session.get('expires_at', 0):
            return val
        refresh = _session.get('refresh_token')
        if refresh and CLIENT_ID:
            params = {'f':'json','client_id':CLIENT_ID,'grant_type':'refresh_token','refresh_token':refresh}
            if CLIENT_SECRET:
                params['client_secret'] = CLIENT_SECRET
            try:
                d = arcgis_request(TOKEN_URL, params)
                _session.update(access_token=d['access_token'],
                                expires_at=time.time() + int(d.get('expires_in', 3600)) - 60,
                                refresh_token=d.get('refresh_token', refresh))
                return d['access_token']
            except (HTTPException, KeyError):
                _session.clear()
        raise HTTPException(401, 'ArcGIS login expired; visit /auth/arcgis/login')


def layer_json(url, extra=None):
    payload = {'f':'json','token':token()}
    if extra:
        payload.update(extra)
    return arcgis_request(url, payload)


def map_feature(feature):
    attrs = feature.get('attributes') or {}
    geom = feature.get('geometry') or {}
    return {'asset_code': str(attrs.get('asset_code') or '').strip(),
            'asset_type': str(attrs.get('asset_type') or '').strip(),
            'substation': str(attrs.get('substation') or '').strip(),
            'bay_code': str(attrs.get('bay_code') or '').strip(),
            'voltage_kv': attrs.get('voltage_kv'),
            'latitude': geom.get('y'), 'longitude': geom.get('x')}


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=True, default=str).encode()).hexdigest()


def ensure_tables(con):
    # Stage 3 created this two-key registry. Extend it in place; existing import IDs are preserved.
    con.execute('''CREATE TABLE IF NOT EXISTS arcgis_imports (
        source_layer TEXT NOT NULL, source_oid TEXT NOT NULL,
        submission_id TEXT NOT NULL, imported_at TEXT NOT NULL,
        PRIMARY KEY(source_layer, source_oid))''')
    cols = {r['name'] for r in con.execute('PRAGMA table_info(arcgis_imports)')}
    for name, datatype in [('source_globalid','TEXT'), ('source_hash','TEXT'),
                           ('source_edit_ms','INTEGER'), ('last_seen_at','TEXT')]:
        if name not in cols:
            con.execute(f'ALTER TABLE arcgis_imports ADD COLUMN {name} {datatype}')
    con.execute('''CREATE TABLE IF NOT EXISTS arcgis_sync_conflicts (
        source_layer TEXT NOT NULL, source_oid TEXT NOT NULL,
        submission_id TEXT NOT NULL, source_hash TEXT NOT NULL,
        detected_at TEXT NOT NULL,
        PRIMARY KEY(source_layer, source_oid))''')


def get_features():
    if not LAYER or '/FeatureServer/' not in LAYER or not LAYER.split('/')[-1].isdigit():
        raise HTTPException(500, 'Set ARCGIS_LAYER_URL to a FeatureServer layer URL ending in /0')
    info = layer_json(LAYER)
    oid_field = info.get('objectIdField') or info.get('objectIdFieldName') or 'objectid'
    # Return IDs first to avoid silently syncing only the first page.
    ids_data = layer_json(LAYER + '/query', {'where':'1=1','returnIdsOnly':'true','f':'json'})
    ids = sorted(ids_data.get('objectIds') or [])
    truncated = len(ids) > MAX_FEATURES
    ids = ids[:MAX_FEATURES]
    features = []
    for n in range(0, len(ids), 100):
        segment = ids[n:n+100]
        res = layer_json(LAYER + '/query', {'objectIds': ','.join(map(str,segment)),
                   'outFields':'*','returnGeometry':'true','outSR':4326,'f':'json'})
        features.extend(res.get('features', []))
    return oid_field, features, truncated


def do_sync():
    if not _sync_lock.acquire(blocking=False):
        raise HTTPException(409, 'ArcGIS synchronization is already running')
    _runtime['running'] = True
    _runtime['last_attempt'] = now()
    try:
        token()  # Fail fast when not authenticated.
        oid_field, features, truncated = get_features()
        import main as m
        result = {'imported':0,'updated':0,'unchanged':0,'approved_conflicts':0,
                  'errors':0,'batch_returned':len(features),'truncated':truncated}
        with m.connect() as con:
            ensure_tables(con)
            for feature in features:
                attrs = feature.get('attributes') or {}
                oid = attrs.get(oid_field)
                if oid is None:
                    # Some ArcGIS services capitalize the object ID field.
                    oid = next((v for k,v in attrs.items() if k.lower()==oid_field.lower()), None)
                if oid is None:
                    result['errors'] += 1
                    continue
                source_oid = str(oid)
                source_globalid = str(next((v for k,v in attrs.items() if k.lower()=='globalid'), '') or '')
                edit_ms = next((v for k,v in attrs.items() if k.lower()=='editdate'), None)
                value = map_feature(feature)
                digest = fingerprint(value)
                try:
                    asset = m.AssetSubmission(**value)
                except Exception:
                    result['errors'] += 1
                    continue
                try:
                    # A savepoint isolates one bad record, allowing the rest of the batch to proceed.
                    con.execute('SAVEPOINT arcgis_record')
                    registry = con.execute('''SELECT * FROM arcgis_imports
                        WHERE source_layer=? AND source_oid=?''', (LAYER, source_oid)).fetchone()
                    if registry is None:
                        issues = m.validate(con, asset)
                        status = 'REVIEW_REQUIRED' if issues else 'PASSED'
                        rid = str(uuid.uuid4())
                        t = m.now()
                        con.execute('''INSERT INTO submissions
                            (id,asset_code,asset_type,substation,bay_code,voltage_kv,
                             latitude,longitude,status,issues,created_at,review_status,updated_at)
                            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                            (rid,asset.asset_code,asset.asset_type,asset.substation,asset.bay_code,
                             asset.voltage_kv,asset.latitude,asset.longitude,status,
                             json.dumps(issues),t,'PENDING',t))
                        con.execute('''INSERT INTO arcgis_imports
                            (source_layer,source_oid,submission_id,imported_at,
                             source_globalid,source_hash,source_edit_ms,last_seen_at)
                             VALUES (?,?,?,?,?,?,?,?)''',
                            (LAYER,source_oid,rid,t,source_globalid,digest,edit_ms,t))
                        m.audit(con, rid, 'IMPORTED_FROM_SURVEY123', 'ArcGIS Sync',
                                'Read-only import from hosted feature layer',
                                after={'source_oid':source_oid,'source_globalid':source_globalid,
                                       'status':status})
                        result['imported'] += 1
                    else:
                        rid = registry['submission_id']
                        row = con.execute('SELECT * FROM submissions WHERE id=?',(rid,)).fetchone()
                        if row is None:
                            raise ValueError('An imported source references a missing submission')
                        prev_hash = registry['source_hash']
                        if not prev_hash:
                            # Migration from Stage 3: compare current source fields to saved local fields.
                            current_local = {key:row[key] for key in value}
                            if fingerprint(current_local) == digest:
                                prev_hash = digest
                        if prev_hash == digest:
                            con.execute('''UPDATE arcgis_imports SET source_hash=?,source_globalid=?,
                                source_edit_ms=?,last_seen_at=? WHERE source_layer=? AND source_oid=?''',
                                (digest,source_globalid,edit_ms,m.now(),LAYER,source_oid))
                            con.execute('DELETE FROM arcgis_sync_conflicts WHERE source_layer=? AND source_oid=?',
                                        (LAYER,source_oid))
                            result['unchanged'] += 1
                        elif row['review_status'] == 'APPROVED':
                            # Never silently rewrite a supervisor-approved record.
                            existing = con.execute('''SELECT source_hash FROM arcgis_sync_conflicts
                                WHERE source_layer=? AND source_oid=?''', (LAYER,source_oid)).fetchone()
                            if not existing or existing['source_hash'] != digest:
                                con.execute('''INSERT OR REPLACE INTO arcgis_sync_conflicts
                                    (source_layer,source_oid,submission_id,source_hash,detected_at)
                                    VALUES (?,?,?,?,?)''', (LAYER,source_oid,rid,digest,m.now()))
                                m.audit(con,rid,'ARCGIS_SOURCE_EDIT_CONFLICT','ArcGIS Sync',
                                        'Source changed; approved local record preserved',
                                        after={'source_oid':source_oid,'source_globalid':source_globalid})
                            result['approved_conflicts'] += 1
                        else:
                            before = m.clean_record(row)
                            issues = m.validate(con,asset,rid)
                            status = 'REVIEW_REQUIRED' if issues else 'PASSED'
                            con.execute('''UPDATE submissions SET asset_code=?,asset_type=?,substation=?,bay_code=?,
                                voltage_kv=?,latitude=?,longitude=?,status=?,issues=?,
                                review_status='PENDING',updated_at=? WHERE id=?''',
                                (asset.asset_code,asset.asset_type,asset.substation,asset.bay_code,
                                 asset.voltage_kv,asset.latitude,asset.longitude,status,
                                 json.dumps(issues),m.now(),rid))
                            con.execute('''UPDATE arcgis_imports SET source_hash=?,source_globalid=?,
                                source_edit_ms=?,last_seen_at=? WHERE source_layer=? AND source_oid=?''',
                                (digest,source_globalid,edit_ms,m.now(),LAYER,source_oid))
                            con.execute('DELETE FROM arcgis_sync_conflicts WHERE source_layer=? AND source_oid=?',
                                        (LAYER,source_oid))
                            m.audit(con,rid,'SOURCE_EDIT_SYNCED','ArcGIS Sync',
                                    'Survey123 source edit imported and QC rerun',
                                    before=before,after={'status':status,'issues':issues,
                                                         'source_oid':source_oid})
                            result['updated'] += 1
                    con.execute('RELEASE SAVEPOINT arcgis_record')
                except Exception:
                    con.execute('ROLLBACK TO SAVEPOINT arcgis_record')
                    con.execute('RELEASE SAVEPOINT arcgis_record')
                    result['errors'] += 1
            # Counts include previously unresolved conflicts from prior syncs.
            result['unresolved_conflicts'] = con.execute('SELECT COUNT(*) FROM arcgis_sync_conflicts').fetchone()[0]
        _runtime['last_success'] = now()
        _runtime['last_error'] = None
        _runtime['last_result'] = result
        return result
    except Exception as exc:
        _runtime['last_error'] = str(getattr(exc,'detail',exc))[:300]
        raise
    finally:
        _runtime['running'] = False
        _sync_lock.release()


def poller(stop):
    # An immediate sync follows login (via _wake); otherwise poll at a steady interval.
    while not stop.is_set():
        _wake.wait(POLL_SECONDS)
        _wake.clear()
        if stop.is_set():
            break
        with _session_lock:
            active = bool(_session.get('access_token'))
        if active:
            try:
                do_sync()
            except Exception:
                pass  # Error is published via /api/arcgis/sync-status.


@asynccontextmanager
async def lifespan(app):
    if STAGING_HOLD:
        # The staging security hold does not start background synchronization.
        yield
        return
    stop = threading.Event()
    thread = threading.Thread(target=poller,args=(stop,),name='ArcGIS-demo-poller',daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        _wake.set()
        thread.join(timeout=3)


router = APIRouter(tags=['ArcGIS Survey123'], lifespan=lifespan)


@router.get('/auth/arcgis/login')
def login():
    if not CLIENT_ID:
        raise HTTPException(500,'Set ARCGIS_CLIENT_ID in backend/.env first')
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    state = secrets.token_urlsafe(24)
    _pending[state] = {'verifier':verifier,'created':time.time()}
    args = {'client_id':CLIENT_ID,'response_type':'code','redirect_uri':CALLBACK,
            'state':state,'code_challenge':challenge,'code_challenge_method':'S256'}
    return RedirectResponse(AUTHORIZE + '?' + urlencode(args))


@router.get('/auth/arcgis/callback',response_class=HTMLResponse)
def callback(code:str='',state:str='',error:str=''):
    if error:
        raise HTTPException(400,'ArcGIS authorization declined or failed')
    entry = _pending.pop(state,None)
    if not code or not entry or time.time()-entry['created'] > 600:
        raise HTTPException(400,'Invalid or expired OAuth state; restart login')
    params = {'client_id':CLIENT_ID,'grant_type':'authorization_code','code':code,
              'redirect_uri':CALLBACK,'code_verifier':entry['verifier'],'f':'json'}
    if CLIENT_SECRET:
        params['client_secret'] = CLIENT_SECRET
    d = arcgis_request(TOKEN_URL,params)
    if 'access_token' not in d:
        raise HTTPException(502,'ArcGIS did not provide access token')
    with _session_lock:
        _session.clear()
        _session.update(access_token=d['access_token'],
                        expires_at=time.time()+int(d.get('expires_in',3600))-60,
                        refresh_token=d.get('refresh_token'),
                        username=d.get('username','ArcGIS user'))
    _wake.set()
    return HTMLResponse('<h2>ArcGIS connected successfully</h2>'
                        '<p>Auto-sync enabled. Open '
                        '<a href="/api/arcgis/sync-status">sync status</a>.</p>')


@router.get('/api/arcgis/status')
def status():
    with _session_lock:
        connected = bool(_session.get('access_token')) and (time.time() < _session.get('expires_at',0)
                    or bool(_session.get('refresh_token')))
        username = _session.get('username')
    return {'configured':bool(CLIENT_ID and LAYER),'connected':connected,
            'username':username,'layer_url':LAYER,'read_only':True}


@router.get('/api/arcgis/metadata')
def metadata():
    d = layer_json(LAYER)
    return {'layer_name':d.get('name'),'fields':[{'name':f['name'],
            'alias':f.get('alias'),'type':f.get('type')} for f in d.get('fields',[])],
            'geometry_type':d.get('geometryType'),'capabilities':d.get('capabilities')}


@router.post('/api/arcgis/sync')
def sync():
    return do_sync()


@router.get('/api/arcgis/sync-status')
def sync_status():
    return {**status(),**_runtime}


@router.get('/api/arcgis/conflicts')
def conflicts():
    import main as m
    with m.connect() as con:
        ensure_tables(con)
        rows = con.execute('''SELECT c.source_oid, c.submission_id,c.detected_at,
            s.asset_code,s.review_status FROM arcgis_sync_conflicts c
            JOIN submissions s ON s.id=c.submission_id
            ORDER BY c.detected_at DESC''').fetchall()
    return [dict(r) for r in rows]
