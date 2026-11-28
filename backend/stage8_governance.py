"""Stage 8: evidence intake and verification queue for DRAFT reference records.

NO AUTHENTICATED EEP REVIEWER IN THIS MVP.
No approval endpoint; no changes to Stage 6 reference statuses, existing
asset submissions, their approvals, or ArcGIS Online. Run only on localhost.
"""
import csv
import io
import sqlite3
import uuid
from datetime import datetime, timezone
from urllib.parse import urlparse
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator, model_validator
from relationship_registry import conn, initialize

router = APIRouter(prefix='/api/governance', tags=['Stage 8 - Reference Evidence Queue'])


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def setup():
    initialize()
    with conn() as db:
        db.executescript('''
            CREATE TABLE IF NOT EXISTS sems_reference_evidence (
                evidence_id TEXT PRIMARY KEY,
                reference_type TEXT NOT NULL CHECK(reference_type IN ('SUBSTATION','BAY')),
                reference_guid TEXT NOT NULL,
                evidence_type TEXT NOT NULL CHECK(evidence_type IN ('DRAWING','ASSET_REGISTER','SITE_SURVEY','OTHER')),
                evidence_reference TEXT NOT NULL,
                evidence_description TEXT NOT NULL,
                submitted_by TEXT NOT NULL,
                submitted_at TEXT NOT NULL,
                review_state TEXT NOT NULL DEFAULT 'PENDING_VERIFICATION'
                    CHECK(review_state='PENDING_VERIFICATION')
            );
            CREATE INDEX IF NOT EXISTS idx_reference_evidence_target
                ON sems_reference_evidence(reference_type, reference_guid);
        ''')


class EvidenceInput(BaseModel):
    reference_type: str = Field(pattern='^(SUBSTATION|BAY)$')
    reference_guid: str = Field(min_length=4, max_length=100)
    evidence_type: str = Field(pattern='^(DRAWING|ASSET_REGISTER|SITE_SURVEY|OTHER)$')
    evidence_reference: str = Field(min_length=3, max_length=600)
    evidence_description: str = Field(min_length=10, max_length=1000)
    submitted_by: str = Field(min_length=2, max_length=120)

    @field_validator('reference_guid', 'evidence_reference', 'evidence_description', 'submitted_by')
    @classmethod
    def tidy(cls, v):
        v = v.strip()
        if not v or v.lower() in {'string', 'n/a', 'unknown'}:
            raise ValueError('Meaningful value required')
        return v

    @model_validator(mode='after')
    def valid_reference(self):
        r = self.evidence_reference
        # Evidence may be a document ID, controlled file path, or https URL.
        if '://' in r and (urlparse(r).scheme != 'https' or not urlparse(r).netloc):
            raise ValueError('Evidence URLs must use HTTPS')
        return self


def target_exists(db, kind, guid):
    table, key = (
        ('sems_substation_registry', 'substation_guid') if kind == 'SUBSTATION'
        else ('sems_bay_registry', 'bay_guid')
    )
    return db.execute(f'SELECT 1 FROM {table} WHERE {key}=?', (guid,)).fetchone() is not None


@router.get('/queue')
def review_queue():
    setup()
    with conn() as db:
        substations = [dict(r) for r in db.execute('''
            SELECT s.substation_guid AS reference_guid, s.substation_code AS code,
                   s.name AS label, s.reference_status AS registry_status,
                   COUNT(e.evidence_id) AS evidence_count
            FROM sems_substation_registry s
            LEFT JOIN sems_reference_evidence e
              ON e.reference_type='SUBSTATION' AND e.reference_guid=s.substation_guid
            GROUP BY s.substation_guid
            ORDER BY s.name''')]
        bays = [dict(r) for r in db.execute('''
            SELECT b.bay_guid AS reference_guid, b.bay_code AS code,
                   s.name || ' / ' || b.bay_code AS label,
                   b.reference_status AS registry_status, COUNT(e.evidence_id) AS evidence_count
            FROM sems_bay_registry b
            JOIN sems_substation_registry s ON b.substation_guid=s.substation_guid
            LEFT JOIN sems_reference_evidence e
              ON e.reference_type='BAY' AND e.reference_guid=b.bay_guid
            GROUP BY b.bay_guid
            ORDER BY s.name,b.bay_code''')]
        evidence = [dict(r) for r in db.execute('''
            SELECT * FROM sems_reference_evidence ORDER BY submitted_at DESC''')]
    for row in substations:
        row['reference_type'] = 'SUBSTATION'
        row['verification_state'] = 'EVIDENCE_SUBMITTED' if row['evidence_count'] else 'EVIDENCE_MISSING'
    for row in bays:
        row['reference_type'] = 'BAY'
        row['verification_state'] = 'EVIDENCE_SUBMITTED' if row['evidence_count'] else 'EVIDENCE_MISSING'
    return {
        'reference_records': substations + bays,
        'evidence': evidence,
        'notice': 'Evidence submission does NOT establish authoritative verification. All Stage 6 records remain DRAFT.',
        'approval_enabled': False,
    }


@router.post('/evidence', status_code=201)
def submit_evidence(value: EvidenceInput):
    setup()
    evidence_id = str(uuid.uuid4())
    with conn() as db:
        if not target_exists(db, value.reference_type, value.reference_guid):
            raise HTTPException(404, 'Reference record not found in Stage 6 registry')
        db.execute('''INSERT INTO sems_reference_evidence
           (evidence_id,reference_type,reference_guid,evidence_type,evidence_reference,
            evidence_description,submitted_by,submitted_at)
           VALUES(?,?,?,?,?,?,?,?)''',
           (evidence_id, value.reference_type, value.reference_guid, value.evidence_type,
            value.evidence_reference, value.evidence_description, value.submitted_by,
            timestamp()))
    return {
        'evidence_id': evidence_id,
        'review_state': 'PENDING_VERIFICATION',
        'reference_status': 'DRAFT',
        'notice': 'Document reference recorded. No EEP approval or source-file upload has occurred.',
    }


@router.get('/export.csv')
def export_queue_csv():
    data = review_queue()
    output = io.StringIO(newline='')
    fields = ['reference_type','reference_guid','code','label','registry_status',
              'evidence_count','verification_state']
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    for record in data['reference_records']:
        writer.writerow({k:record.get(k,'') for k in fields})
    return StreamingResponse(iter([output.getvalue().encode('utf-8-sig')]),
        media_type='text/csv; charset=utf-8', headers={
            'Content-Disposition':'attachment; filename="EEP_SEMS_Stage8_Reference_Verification_Queue.csv"',
            'Cache-Control':'no-store'
        })
