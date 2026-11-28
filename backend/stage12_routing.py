"""Stage 12: manual, idempotent conversion of engineering QC to Stage 10 planning cases.

Reads Stage 9 acceptance, writes ONLY Stage 10 case/event tables on explicit local demo action.
No automatic assignments, ArcGIS writes, source/approval edits or formal EEP acceptance.
"""
import csv
import io
import os
import sqlite3
import uuid
from collections import Counter
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from relationship_registry import conn
from stage9_acceptance import _load_records, _prepare
from stage10_dispatch import db_init, guard, utc_now

router = APIRouter(prefix='/api/routing', tags=['Stage 12 - QC Responsibility Routing (DEMO)'])

# Policy suggestions only. No identity, credentials, team register or real SLA is implied.
POLICIES = {
 'QC_ATTRIBUTE': ('DATA_STEWARD','DESK_REVIEW','HIGH','Verify source attributes against the equipment schema'),
 'QC_GPS': ('FIELD_COORDINATOR','FIELD_REVISIT','HIGH','Check coordinate evidence before authorizing site revisit'),
 'RELATIONSHIP_MISMATCH': ('SUBSTATION_ENGINEER','DESK_REVIEW','HIGH','Review bay/substation link against approved single-line diagram'),
 'REFERENCE_DATA_PENDING': ('REFERENCE_CUSTODIAN','REFERENCE_REVIEW','MEDIUM','Check authoritative substation/bay registry and drawings'),
 'EVIDENCE_MISSING': ('REFERENCE_CUSTODIAN','REFERENCE_REVIEW','MEDIUM','Locate approved reference evidence; do not dispatch a surveyor'),
}

class GenerateRequest(BaseModel):
    include_reference_gaps: bool = True
    dry_run: bool = True


def _existing(db):
    return {(r['submission_id'], r['rule_code']): (r['case_id'],r['status']) for r in db.execute('SELECT submission_id,rule_code,case_id,status FROM sems_dispatch_cases')}


def _candidate(asset, code, reason):
    team,cat,priority,action=POLICIES[code]
    return {
      'submission_id':asset['submission_id'], 'asset_code':asset['asset_code'],
      'substation':asset.get('substation') or '', 'bay_code':asset.get('bay_code') or '',
      'rule_code': 'AUTO-'+code, 'issue':reason[:500], 'title':f'{code.replace("_"," ")}: {asset["asset_code"]}'[:220],
      'suggested_team':team, 'category':cat,'priority':priority,
      'recommended_action':action,'needs_field_revisit':cat=='FIELD_REVISIT',
      'source_globalid':asset.get('source_globalid') or '',
      'source_layer':asset.get('source_system') or '',
      'acceptance_state':asset['acceptance_state'],
      'status':'NEW','existing_case_id':None,'existing_case_status':None,
    }


def _candidates(records, include_refs):
    out=[]
    for a in records:
        # No claims for unknown/missing acceptance API states.
        if a['acceptance_state']=='CORRECTION_REQUIRED':
            reasons=a.get('blocking_reasons') or []
            issues='; '.join(reasons)
            if a.get('needs_field_revisit'):
                out.append(_candidate(a,'QC_GPS',issues or 'GPS requires investigation'))
            if a.get('relationship_qc')=='RELATIONSHIP_MISMATCH':
                out.append(_candidate(a,'RELATIONSHIP_MISMATCH',issues or 'Relationship mismatch'))
            if a.get('attribute_qc')!='PASSED':
                out.append(_candidate(a,'QC_ATTRIBUTE',issues or 'Attribute QC failed'))
            if not out or out[-1]['submission_id']!=a['submission_id']:
                # Conservative fallback for blocked assets with no categorized issue.
                out.append(_candidate(a,'QC_ATTRIBUTE',issues or 'Unclassified blocking QC finding; manual triage required'))
        elif include_refs and a['acceptance_state'] in ('REFERENCE_PENDING','EVIDENCE_PENDING'):
            out.append(_candidate(a,'REFERENCE_DATA_PENDING' if a['acceptance_state']=='REFERENCE_PENDING' else 'EVIDENCE_MISSING',
                                  '; '.join(a.get('advisory_reasons') or []) or a['acceptance_state']))
    return out


def _snapshot(include_refs=True):
    _prepare(); db_init()
    with conn() as db:
        rows=_candidates(_load_records(db),include_refs)
        existing=_existing(db)
    for c in rows:
        match=existing.get((c['submission_id'],c['rule_code']))
        if match:
            c['status']='EXISTING'
            c['existing_case_id'],c['existing_case_status']=match
    return rows

@router.get('/status')
def status():
    return {'stage':12,'read_only_by_default':True,'writes_enabled':os.getenv('STAGE10_DEMO_WRITES')=='1',
            'automatic_dispatch':False,'authenticated':False,'formal_approval':False,
            'notice':'Rule-based suggestions only. Review each candidate; local demo write action cannot assign or notify surveyors.'}

@router.get('/preview')
def preview(include_reference_gaps:bool=True):
    rows=_snapshot(include_reference_gaps)
    return {'total_candidates':len(rows),'new_candidates':sum(c['status']=='NEW' for c in rows),
            'existing_cases':sum(c['status']=='EXISTING' for c in rows),
            'by_category':dict(Counter(c['category'] for c in rows)),
            'cases':rows,'notice':'Preview only. Team recommendations are generic and not verified staff assignments.'}

@router.post('/generate')
def generate(payload:GenerateRequest):
    if not payload.dry_run: guard()
    _prepare();db_init()
    with conn() as db:
        db.execute('BEGIN IMMEDIATE')
        candidates=_candidates(_load_records(db),payload.include_reference_gaps)
        existing=_existing(db)
        created=[];skipped=[]
        for c in candidates:
            key=(c['submission_id'],c['rule_code'])
            if key in existing:
                skipped.append({'submission_id':key[0],'rule_code':key[1],'existing_case_id':existing[key][0]})
                continue
            if payload.dry_run: continue
            ts=utc_now(); case_id=str(uuid.uuid4()); event_id=str(uuid.uuid4())
            db.execute('''INSERT INTO sems_dispatch_cases
                (case_id,submission_id,source_globalid,source_layer,rule_code,title,category,priority,status,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?)''',
                (case_id,c['submission_id'],c['source_globalid'],c['source_layer'],c['rule_code'],c['title'],c['category'],c['priority'],'OPEN',ts,ts))
            db.execute('''INSERT INTO sems_dispatch_events
                (event_id,case_id,task_id,actor,event_type,note,evidence_reference,event_at)
                VALUES(?,?,?,?,?,?,?,?)''',
                (event_id,case_id,None,'Stage 12 rule engine','AUTO_CASE_PLANNED',
                 ('Suggested '+c['suggested_team']+'; '+c['recommended_action']+'; '+c['issue'])[:1200],'',ts))
            existing[key]=(case_id,'OPEN')
            created.append({'case_id':case_id,'submission_id':key[0],'rule_code':key[1]})
    return {'dry_run':payload.dry_run,'evaluated_candidates':len(candidates),
            'would_create':sum((c['submission_id'],c['rule_code']) not in _existing_from_skips(skipped) for c in candidates) if payload.dry_run else 0,
            'created_count':len(created),'created':created,'skipped_existing':len(skipped),
            'notice':'Planning only; no automatic assignment, notification, ArcGIS updates or engineering approval.'}

def _existing_from_skips(skipped):
    return {(r['submission_id'],r['rule_code']) for r in skipped}

@router.get('/export.csv')
def export_csv(include_reference_gaps:bool=True):
    rows=_snapshot(include_reference_gaps)
    fields=['asset_code','submission_id','substation','bay_code','rule_code','issue','category','priority','suggested_team','recommended_action','status','existing_case_id','acceptance_state']
    out=io.StringIO();w=csv.DictWriter(out,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(rows)
    return StreamingResponse(iter([out.getvalue()]),media_type='text/csv',headers={'Content-Disposition':'attachment; filename="eep_stage12_qc_routing.csv"'})
