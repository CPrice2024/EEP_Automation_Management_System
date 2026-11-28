from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
import importlib
import json
import math
import sqlite3
import uuid
from typing import Literal

from fastapi import APIRouter, FastAPI, HTTPException
from pydantic import BaseModel
from staging_security import STAGING_AUTH_DB, STAGING_HOLD, STAGING_ORIGIN

DB = Path(__file__).with_name('eep_sems.db')

def now():
    return datetime.now(timezone.utc).isoformat()

def connect():
    con = sqlite3.connect(DB, timeout=15)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA busy_timeout=15000')
    return con

@asynccontextmanager
async def lifespan(app: FastAPI):
    if STAGING_HOLD:
        # Staging requests are held; never initialize or migrate the database.
        yield
        return
    with connect() as con:
        con.execute('''CREATE TABLE IF NOT EXISTS submissions (
            id TEXT PRIMARY KEY, asset_code TEXT NOT NULL,
            asset_type TEXT NOT NULL, substation TEXT NOT NULL,
            bay_code TEXT, voltage_kv REAL, latitude REAL,
            longitude REAL, status TEXT NOT NULL,
            issues TEXT NOT NULL, created_at TEXT NOT NULL
        )''')
        cols = {row['name'] for row in con.execute('PRAGMA table_info(submissions)')}
        if 'review_status' not in cols:
            con.execute("ALTER TABLE submissions ADD COLUMN review_status TEXT NOT NULL DEFAULT 'PENDING'")
        if 'updated_at' not in cols:
            con.execute('ALTER TABLE submissions ADD COLUMN updated_at TEXT')
        con.execute('''CREATE TABLE IF NOT EXISTS audit_events (
            id TEXT PRIMARY KEY, submission_id TEXT NOT NULL,
            event_type TEXT NOT NULL, actor TEXT NOT NULL,
            comment TEXT NOT NULL, before_json TEXT,
            after_json TEXT, created_at TEXT NOT NULL
        )''')
        con.execute('CREATE INDEX IF NOT EXISTS idx_audit_submission ON audit_events(submission_id, created_at)')
    yield

app = FastAPI(title='EEP-SEMS Automated QC API', version='0.2.0', lifespan=lifespan)
if STAGING_HOLD:
    from local_auth.staging_hold import StagingOperationalHold
    app.add_middleware(StagingOperationalHold)

class AssetSubmission(BaseModel):
    asset_code: str
    asset_type: str
    substation: str
    bay_code: str | None = None
    voltage_kv: float | None = None
    latitude: float | None = None
    longitude: float | None = None

class Correction(BaseModel):
    asset: AssetSubmission
    actor: str = 'Demo Surveyor'
    comment: str = ''

class ReviewRequest(BaseModel):
    decision: Literal['APPROVED', 'REJECTED']
    reviewer: str
    comment: str = ''

def clean_record(row):
    d = dict(row)
    d['issues'] = json.loads(d['issues'])
    return d

def audit(con, record_id, event, actor, comment, before=None, after=None):
    con.execute('''INSERT INTO audit_events
        (id,submission_id,event_type,actor,comment,before_json,after_json,created_at)
        VALUES (?,?,?,?,?,?,?,?)''', (
        str(uuid.uuid4()), record_id, event, actor.strip(), comment.strip(),
        json.dumps(before) if before is not None else None,
        json.dumps(after) if after is not None else None, now()
    ))

def validate(con, data: AssetSubmission, ignore_id=None):
    issues = []
    for field in ('asset_code', 'asset_type', 'substation'):
        if not getattr(data, field).strip():
            issues.append(f'QC-001: Missing {field}')
    code = data.asset_code.strip()
    exists = con.execute(
        'SELECT 1 FROM submissions WHERE asset_code = ? AND id != ?',
        (code, ignore_id or '')
    ).fetchone()
    if exists:
        issues.append('QC-002: Duplicate asset code')
    if code.lower() in {'string', 'test', 'unknown', 'n/a', 'na', 'none', 'null'}:
        issues.append('QC-006: Placeholder asset code is not allowed')
    if (data.latitude is None or data.longitude is None or
        not math.isfinite(data.latitude) or not math.isfinite(data.longitude) or
        not (-90 <= data.latitude <= 90) or not (-180 <= data.longitude <= 180)):
        issues.append('QC-003: Missing or invalid coordinates')
    # QC-008/009: coarse geographic screening only. NOT proof of substation location.
    lat, lon = data.latitude, data.longitude
    if (lat is not None and lon is not None and
        math.isfinite(lat) and math.isfinite(lon)):
        if abs(lat) < 1e-10 and abs(lon) < 1e-10:
            issues.append('QC-008: Zero GPS coordinates are invalid')
        elif not (3.2 <= lat <= 14.9 and 32.9 <= lon <= 48.1):
            issues.append('QC-009: GPS location outside approximate Ethiopia screening extent')
    if data.asset_type.strip().lower() == 'equipment' and not (data.bay_code or '').strip():
        issues.append('QC-004: Equipment requires a bay')
    if data.voltage_kv not in {15, 25, 33, 66, 132, 230, 400, 500}:
        issues.append('QC-005: Voltage needs verification')
    return issues

@app.get('/')
def home():
    return {'system': 'EEP-SEMS QC Automation', 'status': 'running', 'version': '0.2.0'}

@app.post('/api/submissions')
def create_submission(data: AssetSubmission):
    rec_id = str(uuid.uuid4())
    with connect() as con:
        issues = validate(con, data)
        status = 'REVIEW_REQUIRED' if issues else 'PASSED'
        payload = data.model_dump()
        con.execute('''INSERT INTO submissions
            (id,asset_code,asset_type,substation,bay_code,voltage_kv,latitude,longitude,status,issues,created_at,review_status,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)''', (
            rec_id, data.asset_code.strip(), data.asset_type.strip(),
            data.substation.strip(), (data.bay_code or '').strip(),
            data.voltage_kv, data.latitude, data.longitude, status,
            json.dumps(issues), now(), 'PENDING', now()
        ))
        audit(con, rec_id, 'SUBMITTED', 'Demo Surveyor', 'Initial submission', after=payload)
    return {'id': rec_id, 'status': status, 'issues': issues, 'review_status': 'PENDING'}

@app.get('/api/submissions')
def list_submissions():
    with connect() as con:
        rows = con.execute('SELECT * FROM submissions ORDER BY created_at DESC').fetchall()
    return [clean_record(r) for r in rows]

@app.get('/api/dashboard/summary')
def dashboard_summary():
    with connect() as con:
        rows = con.execute('SELECT status, COUNT(*) AS total FROM submissions GROUP BY status').fetchall()
        approved = con.execute("SELECT COUNT(*) FROM submissions WHERE review_status = 'APPROVED'").fetchone()[0]
    counts = {r['status']: r['total'] for r in rows}
    return {'total': sum(counts.values()), 'passed': counts.get('PASSED', 0),
            'review_required': counts.get('REVIEW_REQUIRED', 0), 'approved': approved}

@app.put('/api/submissions/{submission_id}')
def correct_submission(submission_id: str, correction: Correction):
    if not correction.actor.strip():
        raise HTTPException(422, 'Actor is required')
    with connect() as con:
        row = con.execute('SELECT * FROM submissions WHERE id = ?', (submission_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Submission not found')
        before = clean_record(row)
        if before['review_status'] == 'APPROVED':
            raise HTTPException(409, 'Approved submission is locked. Reopen first.')
        registry = con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='arcgis_imports'").fetchone()
        if registry and con.execute('SELECT 1 FROM arcgis_imports WHERE submission_id=?', (submission_id,)).fetchone():
            raise HTTPException(409, 'Survey123-owned record: correct the source in ArcGIS; auto-sync will recheck it')
        data = correction.asset
        issues = validate(con, data, submission_id)
        status = 'REVIEW_REQUIRED' if issues else 'PASSED'
        con.execute('''UPDATE submissions SET asset_code=?,asset_type=?,substation=?,bay_code=?,
            voltage_kv=?,latitude=?,longitude=?,status=?,issues=?,review_status='PENDING',updated_at=?
            WHERE id=?''', (
            data.asset_code.strip(), data.asset_type.strip(), data.substation.strip(),
            (data.bay_code or '').strip(), data.voltage_kv, data.latitude,
            data.longitude, status, json.dumps(issues), now(), submission_id
        ))
        after = {**data.model_dump(), 'status': status, 'issues': issues, 'review_status': 'PENDING'}
        audit(con, submission_id, 'CORRECTED_AND_RECHECKED', correction.actor,
              correction.comment, before=before, after=after)
    return {'id': submission_id, 'status': status, 'issues': issues, 'review_status': 'PENDING'}

@app.post('/api/submissions/{submission_id}/review')
def review_submission(submission_id: str, req: ReviewRequest):
    if not req.reviewer.strip():
        raise HTTPException(422, 'Reviewer is required')
    with connect() as con:
        row = con.execute('SELECT * FROM submissions WHERE id=?', (submission_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Submission not found')
        before = clean_record(row)
        if before['review_status'] == 'APPROVED':
            raise HTTPException(409, 'Already approved')
        if req.decision == 'APPROVED':
            data = AssetSubmission(**{key:before.get(key) for key in AssetSubmission.model_fields})
            fresh_issues = validate(con, data, submission_id)
            if fresh_issues or before['status'] != 'PASSED':
                raise HTTPException(409, 'Cannot approve: QC issues must be resolved first: ' + '; '.join(fresh_issues))
        con.execute('UPDATE submissions SET review_status=?,updated_at=? WHERE id=?',
                    (req.decision, now(), submission_id))
        audit(con, submission_id, req.decision, req.reviewer, req.comment,
              before={'review_status': before['review_status']},
              after={'review_status': req.decision})
    return {'id': submission_id, 'review_status': req.decision}

@app.get('/api/submissions/{submission_id}/history')
def submission_history(submission_id: str):
    with connect() as con:
        if con.execute('SELECT 1 FROM submissions WHERE id=?', (submission_id,)).fetchone() is None:
            raise HTTPException(404, 'Submission not found')
        rows = con.execute('''SELECT * FROM audit_events WHERE submission_id=?
            ORDER BY created_at DESC, rowid DESC''', (submission_id,)).fetchall()
    return [dict(r) for r in rows]

@app.get('/api/approved-assets')
def approved_assets():
    with connect() as con:
        rows = con.execute("SELECT * FROM submissions WHERE review_status='APPROVED' ORDER BY updated_at DESC").fetchall()
    return [clean_record(r) for r in rows]


class ReopenRequest(BaseModel):
    reviewer: str
    comment: str

@app.post('/api/submissions/{submission_id}/reopen')
def reopen_submission(submission_id: str, req: ReopenRequest):
    # Demo-only: reviewer identity is self-reported, NOT authenticated.
    if not req.reviewer.strip() or not req.comment.strip():
        raise HTTPException(422, 'Reviewer and reason are required')
    with connect() as con:
        row = con.execute('SELECT * FROM submissions WHERE id=?', (submission_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Submission not found')
        before = clean_record(row)
        if before['review_status'] not in ('APPROVED', 'NEEDS_REVALIDATION'):
            raise HTTPException(409, 'Reopen requires an approved or flagged record')
        data = AssetSubmission(**{key:before.get(key) for key in AssetSubmission.model_fields})
        issues = validate(con, data, submission_id)
        status = 'REVIEW_REQUIRED' if issues else 'PASSED'
        con.execute("UPDATE submissions SET status=?,issues=?,review_status='REOPENED',updated_at=? WHERE id=?",
                    (status, json.dumps(issues), now(), submission_id))
        audit(con, submission_id, 'REOPENED_FOR_CORRECTION', req.reviewer, req.comment,
              before={'status':before['status'],'review_status':before['review_status'],'issues':before['issues']},
              after={'status':status,'review_status':'REOPENED','issues':issues})
    return {'id':submission_id,'status':status,'review_status':'REOPENED','issues':issues,
            'source_owned':is_source_owned(submission_id)}


def is_source_owned(submission_id):
    with connect() as con:
        table = con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='arcgis_imports'").fetchone()
        return bool(table and con.execute('SELECT 1 FROM arcgis_imports WHERE submission_id=?', (submission_id,)).fetchone())


@app.get('/api/submissions/{submission_id}/provenance')
def provenance(submission_id: str):
    with connect() as con:
        if not con.execute('SELECT 1 FROM submissions WHERE id=?',(submission_id,)).fetchone():
            raise HTTPException(404, 'Submission not found')
    return {'submission_id':submission_id,'source':'SURVEY123' if is_source_owned(submission_id) else 'LOCAL',
            'correction_location':'ArcGIS source' if is_source_owned(submission_id) else 'EEP-SEMS demo dashboard'}

@app.post('/api/qc/revalidate-all')
def revalidate_all():
    """Revalidate existing records; preserve approval audit; flag invalid approvals."""
    result = {'checked':0,'flagged_approvals':0,'qc_changed':0,'unchanged':0}
    with connect() as con:
        for row in con.execute('SELECT * FROM submissions').fetchall():
            before = clean_record(row)
            data = AssetSubmission(**{key:before.get(key) for key in AssetSubmission.model_fields})
            issues = validate(con, data, before['id'])
            status = 'REVIEW_REQUIRED' if issues else 'PASSED'
            review = before['review_status']
            if review == 'APPROVED' and issues:
                review = 'NEEDS_REVALIDATION'
                result['flagged_approvals'] += 1
            changed = (status != before['status'] or issues != before['issues'] or review != before['review_status'])
            if changed:
                con.execute('UPDATE submissions SET status=?,issues=?,review_status=?,updated_at=? WHERE id=?',
                            (status,json.dumps(issues),review,now(),before['id']))
                audit(con,before['id'],'QC_POLICY_REVALIDATED','Stage 5 QC',
                      'Screened against revised demonstration GPS and placeholder rules',
                      before={'status':before['status'],'review_status':before['review_status'],'issues':before['issues']},
                      after={'status':status,'review_status':review,'issues':issues})
                result['qc_changed'] += 1
            else:
                result['unchanged'] += 1
            result['checked'] += 1
    return result

from arcgis_oauth import router as arcgis_router
app.include_router(arcgis_router)

# Stage 6 is additive: relationship screening does not mutate existing approvals.
from relationship_registry import router as relationship_router, initialize as initialize_relationship_registry
if not STAGING_HOLD:
    initialize_relationship_registry()
app.include_router(relationship_router)

from stage7_reporting import router as stage7_router

app.include_router(stage7_router)


from stage8_governance import router as stage8_router

app.include_router(stage8_router)

from stage9_acceptance import router as stage9_router

app.include_router(stage9_router)


from stage10_dispatch import router as stage10_router
app.include_router(stage10_router)

# EEP_STAGE12_QC_ROUTING
from stage12_routing import router as stage12_router
app.include_router(stage12_router)


# EEP_STAGE13_RESPONSE_MONITORING
from stage13_response import router as stage13_router
app.include_router(stage13_router)


# EEP_STAGE14_FIELD_OPERATIONS
from stage14_fieldmap import router as stage14_router
app.include_router(stage14_router)


# Read-only Addis reference dataset (NOT authoritative)
from addis_reference_api import router as addis_reference_router
app.include_router(addis_reference_router)


# EEP_RECONCILIATION_V1: advisory, read-only cross-dataset matching
from stage_reconciliation import router as reconciliation_router
app.include_router(reconciliation_router)

# Explicit staging-only integration. Existing databases are never initialized
# here; the auth store must be separate, pre-provisioned and reviewed.
if STAGING_HOLD:
    if bool(STAGING_AUTH_DB) != bool(STAGING_ORIGIN):
        raise RuntimeError('Staging auth database and HTTPS origin must be configured together')
    if STAGING_AUTH_DB:
        staging_auth_path = Path(STAGING_AUTH_DB).resolve()
        if not staging_auth_path.is_file() or staging_auth_path == DB.resolve():
            raise RuntimeError('Staging auth database must be an existing separate file')
        from local_auth.http_prototype import create_auth_router
        from local_auth.scoped_dispatch import create_scoped_dispatch_router
        app.include_router(create_auth_router(staging_auth_path, STAGING_ORIGIN))
        app.include_router(create_scoped_dispatch_router(staging_auth_path, DB, STAGING_ORIGIN))
