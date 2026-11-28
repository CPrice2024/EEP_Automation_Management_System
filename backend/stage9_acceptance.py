"""EEP-SEMS Stage 9: read-only engineering acceptance screening.

Reads the Stage 5 submissions, Stage 6 DRAFT reference registries, and
Stage 8 evidence references. Does NOT modify any current approvals,
registries, audit trails, source features, or Survey123 records.

The term 'ACCEPTANCE_READY' (not normally attainable with the DRAFT-only
Stage 6 registry) means eligible for an authenticated engineering review,
NOT approved by EEP.
"""
import csv
import io
import json
from collections import Counter
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from relationship_registry import conn, initialize, evaluate

router = APIRouter(prefix='/api/acceptance', tags=['Stage 9 - Engineering Acceptance Screening'])

COLUMNS = [
    'submission_id','asset_code','asset_type','substation','bay_code',
    'attribute_qc','existing_review','relationship_qc','evidence_state',
    'acceptance_state','priority','blocking_reasons','advisory_reasons',
    'needs_field_revisit','source_system','source_globalid','last_updated_at',
]


def _exists(db, name):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def _issue_list(raw):
    if not raw:
        return []
    try:
        v = json.loads(raw)
        if isinstance(v, list):
            return [str(x) for x in v]
        return ['Unexpected QC issue format; manual review required']
    except (TypeError, ValueError):
        return ['QC issue data unreadable; manual review required']


def _evidence_state(db, substation_guid, bay_guid):
    if not _exists(db, 'sems_reference_evidence'):
        return 'EVIDENCE_NOT_REGISTERED', ['Stage 8 evidence table unavailable']
    if not substation_guid or not bay_guid:
        return 'EVIDENCE_NOT_REGISTERED', ['Substation/bay reference not established']
    counts = db.execute('''
      SELECT reference_type, COUNT(*) AS n
      FROM sems_reference_evidence
      WHERE (reference_type='SUBSTATION' AND reference_guid=?)
         OR (reference_type='BAY' AND reference_guid=?)
      GROUP BY reference_type
    ''', (substation_guid, bay_guid)).fetchall()
    counts = {r['reference_type']:r['n'] for r in counts}
    missing = [t for t in ('SUBSTATION','BAY') if counts.get(t,0)==0]
    if missing:
        return 'EVIDENCE_MISSING', ['No evidence reference for: ' + ', '.join(missing)]
    return 'EVIDENCE_SUBMITTED_UNVERIFIED', ['Evidence references exist but were not authenticated/approved']


def _source_info(db, submission_id):
    if not _exists(db,'arcgis_imports'):
        return 'LOCAL_OR_UNKNOWN', ''
    fields = {r['name'] for r in db.execute('PRAGMA table_info(arcgis_imports)')}
    if 'submission_id' not in fields:
        return 'UNKNOWN', ''
    row = db.execute('SELECT * FROM arcgis_imports WHERE submission_id=? LIMIT 1', (submission_id,)).fetchone()
    if not row:
        return 'LOCAL', ''
    data = dict(row)
    # ArcGIS import implementations vary; do not invent an absent GlobalID.
    return 'ARCGIS_SURVEY123', str(data.get('source_globalid') or data.get('globalid') or data.get('arcgis_globalid') or '')


def _evaluate_one(db, r):
    result = evaluate(db, r)
    issues = _issue_list(r['issues'])
    blocking, advisory = [], []
    state = result['relationship_status']
    name = (r['substation'] or '').strip()
    code = (r['bay_code'] or '').strip()
    ss = db.execute('SELECT * FROM sems_substation_registry WHERE name=? COLLATE NOCASE', (name,)).fetchone()
    bay = None
    if ss and code:
        bay = db.execute('SELECT * FROM sems_bay_registry WHERE substation_guid=? AND bay_code=? COLLATE NOCASE',
                         (ss['substation_guid'], code)).fetchone()

    evidence, evidence_messages = _evidence_state(db, ss['substation_guid'] if ss else None,
                                                    bay['bay_guid'] if bay else None)
    if r['status'] != 'PASSED' or issues:
        blocking.append('Basic asset QC has not passed')
        blocking.extend(issues)
    if state == 'RELATIONSHIP_MISMATCH':
        blocking.append('Relationship mismatch requires correction / engineering investigation')
        blocking.extend(result['messages'])
    elif state != 'REFERENCE_DATA_PENDING':
        # Safe default for unknown/new relationship outcomes.
        advisory.append('Unexpected relationship state: ' + str(state))
    else:
        advisory.extend(result['messages'])
    if r['review_status'] != 'APPROVED':
        advisory.append('Existing local review is not APPROVED')
    advisory.extend(evidence_messages)

    # Approved local review alone never implies engineering acceptance.
    # Stage 6 explicitly cannot mark records as verified: DRAFT-only registry.
    references_authoritative = bool(ss and bay and ss['reference_status'] == 'VERIFIED' and bay['reference_status'] == 'VERIFIED')
    if blocking:
        acceptance_state = 'CORRECTION_REQUIRED'
    elif not references_authoritative:
        acceptance_state = 'REFERENCE_PENDING'
    elif evidence != 'EVIDENCE_VERIFIED':
        acceptance_state = 'EVIDENCE_PENDING'
    elif r['review_status'] != 'APPROVED':
        acceptance_state = 'REVIEW_PENDING'
    else:
        acceptance_state = 'ACCEPTANCE_READY'

    # A field revisit should not be inferred from every administrative/reference gap.
    # Flag only actionable field-data issues; other cases require desk review first.
    physical_issue_codes = ('QC-003','QC-008','QC-009')
    needs_revisit = any(any(x.startswith(prefix) for prefix in physical_issue_codes) for x in issues)
    priority = 'HIGH' if blocking else ('MEDIUM' if acceptance_state != 'ACCEPTANCE_READY' else 'LOW')
    source, globalid = _source_info(db, r['id'])
    return {
        'submission_id':r['id'], 'asset_code':r['asset_code'], 'asset_type':r['asset_type'],
        'substation':r['substation'], 'bay_code':r['bay_code'],
        'attribute_qc':r['status'], 'existing_review':r['review_status'],
        'relationship_qc':state, 'evidence_state':evidence,
        'acceptance_state':acceptance_state, 'priority':priority,
        'blocking_reasons':blocking, 'advisory_reasons':advisory,
        'needs_field_revisit':needs_revisit, 'source_system':source,
        'source_globalid':globalid, 'last_updated_at':r['updated_at'],
    }


def _load_records(db):
    rows = db.execute('SELECT * FROM submissions ORDER BY created_at DESC').fetchall()
    return [_evaluate_one(db,r) for r in rows]


def _prepare():
    # Stage 6 initialize is idempotent, and only creates missing registry tables.
    initialize()


@router.get('/summary')
def acceptance_summary():
    _prepare()
    with conn() as db:
        rows = _load_records(db)
    return {
        'generated_at_utc':datetime.now(timezone.utc).isoformat(),
        'total_assets':len(rows),
        'acceptance_states':dict(Counter(r['acceptance_state'] for r in rows)),
        'relationship_states':dict(Counter(r['relationship_qc'] for r in rows)),
        'evidence_states':dict(Counter(r['evidence_state'] for r in rows)),
        'field_revisit_candidates':sum(r['needs_field_revisit'] for r in rows),
        'engineering_acceptance_issued':False,
        'notice':'Advisory-only screening. Existing APPROVED is not engineering acceptance; Stage 6 references are DRAFT.'
    }


@router.get('/records')
def acceptance_records():
    _prepare()
    with conn() as db:
        return _load_records(db)


@router.get('/records/{submission_id}')
def acceptance_record(submission_id: str):
    _prepare()
    with conn() as db:
        r = db.execute('SELECT * FROM submissions WHERE id=?',(submission_id,)).fetchone()
        if r is None:
            raise HTTPException(404,'Asset submission not found')
        return _evaluate_one(db,r)


def _csv(rows, filename):
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf,fieldnames=COLUMNS,extrasaction='ignore')
    writer.writeheader()
    for row in rows:
        record = dict(row)
        record['blocking_reasons'] = ' | '.join(row['blocking_reasons'])
        record['advisory_reasons'] = ' | '.join(row['advisory_reasons'])
        writer.writerow(record)
    return StreamingResponse(iter([buf.getvalue().encode('utf-8-sig')]),media_type='text/csv; charset=utf-8',
      headers={'Content-Disposition':f'attachment; filename="{filename}"','Cache-Control':'no-store'})


@router.get('/export.csv')
def acceptance_export():
    _prepare()
    with conn() as db:
        records = _load_records(db)
    return _csv(records,'EEP_SEMS_Stage9_Asset_Acceptance_Register.csv')


@router.get('/field-revisit-candidates.csv')
def field_revisit_export():
    _prepare()
    with conn() as db:
        records = [r for r in _load_records(db) if r['needs_field_revisit']]
    return _csv(records,'EEP_SEMS_Stage9_Field_Revisit_Candidates.csv')
