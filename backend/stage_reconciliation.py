"""EEP-SEMS additive, READ-ONLY cross-source reconciliation.
No writes to submission or reference databases, ArcGIS, approvals or dispatch cases.
Reference workbook itself is UNVERIFIED. Name matches are only review candidates.
"""
import csv
import io
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

router = APIRouter(prefix='/api/reconciliation', tags=['Addis Asset Reconciliation (read-only)'])
ROOT = Path(__file__).parent
LIVE_DB = ROOT / 'eep_sems.db'
REFERENCE_DB = ROOT / 'addis_power_reference.db'


def normalize(v):
    return re.sub(r'[^a-z0-9]+','',str(v or '').casefold())


def read_db(path):
    if not path.is_file():
        raise HTTPException(503, f'Required database not installed: {path.name}')
    db = sqlite3.connect(f'file:{path.as_posix()}?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    return db


def _get():
    with read_db(LIVE_DB) as live, read_db(REFERENCE_DB) as ref:
        if not live.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='submissions'").fetchone():
            raise HTTPException(503,'Stage 5 submissions table unavailable')
        subs = [dict(r) for r in live.execute('SELECT * FROM submissions ORDER BY created_at DESC')]
        stations = [dict(r) for r in ref.execute('SELECT source_row,substation_guid,substation_name,eep_region,latitude,longitude FROM ref_substations')]
        towers = [dict(r) for r in ref.execute('SELECT source_row,barcode,tower_number,ref_line_key,ref_line_name,latitude,longitude FROM ref_towers')]
        meta = dict(ref.execute('SELECT key,value FROM source_meta').fetchall())
    return subs, stations, towers, meta


def _make_results():
    subs, stations, towers, meta = _get()
    by_station_id=defaultdict(list)
    by_station_name=defaultdict(list)
    by_tower_barcode=defaultdict(list)
    for r in stations:
        by_station_id[normalize(r['substation_guid'])].append(r)
        by_station_name[normalize(r['substation_name'])].append(r)
    for r in towers:
        if normalize(r['barcode']): by_tower_barcode[normalize(r['barcode'])].append(r)
    rows=[]
    for a in subs:
        code=str(a.get('asset_code') or '').strip()
        station=str(a.get('substation') or '').strip()
        asset_type=str(a.get('asset_type') or '').strip()
        ac=normalize(code)
        sn=normalize(station)
        # A submission can match a tower by exact barcode, but should never be auto-merged.
        matches = by_tower_barcode.get(ac,[]) if ac else []
        if matches:
            strength='EXACT_BARCODE_UNVERIFIED' if len(matches)==1 else 'AMBIGUOUS_DUPLICATE_BARCODE'
            for r in matches:
                rows.append(dict(submission_id=a['id'],asset_code=code,asset_type=asset_type,submitted_substation=station,match_type='TOWER',match_status=strength,reference_key=r['barcode'],reference_name=r['ref_line_name'] or '',reference_source_row=r['source_row'],source_status='UNVERIFIED',recommended_action='Review barcode with source register; do not merge automatically'))
            continue
        # No asset ID match: optional candidate substation reference, NOT an equipment match.
        station_matches = (by_station_id.get(sn,[]) or by_station_name.get(sn,[])) if sn else []
        if station_matches:
            for r in station_matches:
                rows.append(dict(submission_id=a['id'],asset_code=code,asset_type=asset_type,submitted_substation=station,match_type='PARENT_SUBSTATION',match_status='CANDIDATE_PARENT_ONLY' if len(station_matches)==1 else 'AMBIGUOUS_PARENT',reference_key=r['substation_guid'],reference_name=r['substation_name'] or '',reference_source_row=r['source_row'],source_status='UNVERIFIED',recommended_action='Confirm parent station identity; equipment is not matched'))
        else:
            rows.append(dict(submission_id=a['id'],asset_code=code,asset_type=asset_type,submitted_substation=station,match_type='NONE',match_status='NO_REFERENCE_MATCH',reference_key='',reference_name='',reference_source_row=None,source_status='UNVERIFIED',recommended_action='Investigate asset class, reference coverage and identifiers before fieldwork'))
    rows.sort(key=lambda x:(x['asset_code'],str(x['reference_source_row'])))
    return rows,{'live_submissions':len(subs),'reference_substations':len(stations),'reference_towers':len(towers),'source_sha256':meta.get('sha256')}


@router.get('/status')
def status():
    return {'available':LIVE_DB.is_file() and REFERENCE_DB.is_file(),'policy':'READ_ONLY; UNVERIFIED_REFERENCE; NO_AUTO_MERGE; NO_DISPATCH', 'source_database':'addis_power_reference.db','live_database':'eep_sems.db','identity_policy':'Exact barcode may be a candidate; station-name matches link only a possible parent station.'}

@router.get('/summary')
def summary():
    rows,counts=_make_results()
    by_status=Counter(r['match_status'] for r in rows)
    unique_submissions=len({r['submission_id'] for r in rows})
    return {**counts,'submissions_screened':unique_submissions,'candidate_rows':len(rows),'by_status':dict(by_status),'automatic_merges':0,'official_approvals':0,'note':'Reference inventory has different coverage from test Survey123 submissions; unmatched towers are not necessarily missing in field.'}

@router.get('/submissions')
def submissions(limit:int=Query(100,ge=1,le=500),offset:int=Query(0,ge=0),status:str|None=None):
    rows,_=_make_results()
    if status:rows=[r for r in rows if r['match_status']==status]
    return {'total':len(rows),'limit':limit,'offset':offset,'items':rows[offset:offset+limit], 'read_only':True}

@router.get('/reference-coverage')
def reference_coverage():
    rows,counts=_make_results()
    # Avoid false coverage claims: possible parent station matches cannot verify individual assets.
    exact_tower_keys={normalize(r['reference_key']) for r in rows if r['match_status']=='EXACT_BARCODE_UNVERIFIED'}
    return {**counts,'reference_towers_with_exact_candidate_barcode':len(exact_tower_keys),'reference_towers_not_linked_to_current_submissions':counts['reference_towers']-len(exact_tower_keys),'meaning':'A not-linked tower is NOT a confirmed missing field asset; coverage and collection scope are unverified.'}

@router.get('/export.csv')
def export_csv():
    rows,_=_make_results()
    columns=['submission_id','asset_code','asset_type','submitted_substation','match_type','match_status','reference_key','reference_name','reference_source_row','source_status','recommended_action']
    output=io.StringIO(newline='')
    writer=csv.DictWriter(output, fieldnames=columns, extrasaction='ignore');writer.writeheader();writer.writerows(rows)
    return StreamingResponse(iter([output.getvalue().encode('utf-8-sig')]),media_type='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename="EEP_SEMS_Reconciliation_Review.csv"','Cache-Control':'no-store'})
