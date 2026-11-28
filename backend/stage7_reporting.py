"""Stage 7: Read-only relationship QA reports for the Stage 6 demo registry.
No changes to approved assets, reference statuses, or the ArcGIS feature layer.
"""
import csv
import io
import json
from collections import Counter
from datetime import datetime, timezone
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from relationship_registry import conn, initialize, evaluate

router = APIRouter(prefix='/api/engineering-report', tags=['Stage 7 - Engineering QA Reporting'])

FIELDS = ['asset_code','submission_id','asset_type','substation','bay_code',
          'voltage_kv','latitude','longitude','qc_status','review_status',
          'relationship_status','candidate_bay_guid','linked_bay_guid',
          'messages','reference_basis']


def _build_rows(db):
    rows = db.execute('SELECT * FROM submissions ORDER BY created_at DESC').fetchall()
    output = []
    for r in rows:
        result = evaluate(db, r)
        link = db.execute('SELECT bay_guid FROM sems_asset_registry_links WHERE submission_id=?', (r['id'],)).fetchone()
        out = {
            'asset_code':r['asset_code'], 'submission_id':r['id'],
            'asset_type':r['asset_type'], 'substation':r['substation'],
            'bay_code':r['bay_code'], 'voltage_kv':r['voltage_kv'],
            'latitude':r['latitude'], 'longitude':r['longitude'],
            'qc_status':r['status'], 'review_status':r['review_status'],
            'relationship_status':result['relationship_status'],
            'candidate_bay_guid':result.get('candidate_bay_guid',''),
            'linked_bay_guid':link['bay_guid'] if link else '',
            'messages':' | '.join(result.get('messages',[])),
            'reference_basis':'DRAFT_ONLY_NOT_EEP_VERIFIED',
        }
        output.append(out)
    return output


@router.get('/summary')
def summary():
    initialize()
    with conn() as db:
        rows = _build_rows(db)
        substation_count = db.execute('SELECT COUNT(*) FROM sems_substation_registry').fetchone()[0]
        bay_count = db.execute('SELECT COUNT(*) FROM sems_bay_registry').fetchone()[0]
        link_count = db.execute('SELECT COUNT(*) FROM sems_asset_registry_links').fetchone()[0]
    counts = Counter(r['relationship_status'] for r in rows)
    return {
        'generated_at_utc':datetime.now(timezone.utc).isoformat(),
        'total_submissions':len(rows), 'draft_substations':substation_count,
        'draft_bays':bay_count, 'draft_links':link_count,
        'relationship_counts':dict(counts),
        'records_with_voltage_warnings':sum('Voltage differs' in r['messages'] for r in rows),
        'records_without_explicit_link':sum(not r['linked_bay_guid'] for r in rows),
        'all_reference_data_authority':'DRAFT_ONLY',
        'note':'Advisory screening only. Does not modify Stage 5 QC or approval states.'
    }


@router.get('/records')
def records():
    initialize()
    with conn() as db:
        return _build_rows(db)


@router.get('/csv')
def download_csv():
    initialize()
    with conn() as db:
        rows = _build_rows(db)
    buffer = io.StringIO(newline='')
    writer = csv.DictWriter(buffer, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerows(rows)
    data = buffer.getvalue().encode('utf-8-sig')
    return StreamingResponse(iter([data]), media_type='text/csv; charset=utf-8', headers={
        'Content-Disposition':'attachment; filename="EEP_SEMS_Stage7_Engineering_QA.csv"',
        'Cache-Control':'no-store',
    })
