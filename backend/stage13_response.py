"""EEP-SEMS Stage 13: read-only response SLA and evidence tracking.

No authentication, messaging, source edits, or formal review authority.
Metrics use Stage 10 demo actor strings and should not be used for employee performance.
"""
import csv
import io
from collections import Counter
from datetime import datetime, timezone
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from relationship_registry import conn
from stage10_dispatch import db_init

router=APIRouter(prefix='/api/response', tags=['Stage 13 - Response Monitoring (DEMO)'])

def parse_time(s):
    if not s:return None
    try:return datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(timezone.utc)
    except (ValueError,TypeError):return None

def report(now=None):
    db_init()
    now=now or datetime.now(timezone.utc)
    with conn() as db:
        cases=[dict(x) for x in db.execute('''SELECT c.case_id,c.submission_id,c.rule_code,c.title,c.category,c.priority,c.status,
          c.created_at,c.updated_at,s.asset_code,s.substation,t.task_id,t.surveyor_id,t.assigned_at,t.due_at,
          t.response_channel,u.display_name AS surveyor,u.team
          FROM sems_dispatch_cases c
          LEFT JOIN submissions s ON c.submission_id=s.id
          LEFT JOIN sems_dispatch_tasks t ON c.case_id=t.case_id
          LEFT JOIN sems_dispatch_staff u ON t.surveyor_id=u.staff_id ORDER BY c.created_at DESC''')]
        events=[dict(x) for x in db.execute('''SELECT e.case_id,e.event_type,e.event_at,e.actor,e.note,e.evidence_reference
          FROM sems_dispatch_events e ORDER BY e.event_at ASC''')]
    by_case={}
    for ev in events:by_case.setdefault(ev['case_id'],[]).append(ev)
    finished={'DEMO_VERIFIED_CLOSED'}
    output=[]
    for case in cases:
        timeline=by_case.get(case['case_id'],[])
        def first(kind):return next((parse_time(x['event_at']) for x in timeline if x['event_type']==kind),None)
        assigned=parse_time(case['assigned_at']);ack=first('ACKNOWLEDGE');submit=first('SUBMIT');closed=first('DEMO_VERIFY_CLOSE');due=parse_time(case['due_at'])
        evidence=[x for x in timeline if x['event_type']=='SUBMIT' and x['evidence_reference'].strip()]
        overdue=bool(due and case['status'] not in finished and now>due)
        ack_hours=round((ack-assigned).total_seconds()/3600,2) if ack and assigned else None
        response_hours=round((submit-assigned).total_seconds()/3600,2) if submit and assigned else None
        if not assigned:next_action='SUPERVISOR_ASSIGN'
        elif case['status']=='ASSIGNED':next_action='SURVEYOR_ACKNOWLEDGE'
        elif case['status'] in ('ACKNOWLEDGED','REWORK_REQUIRED'):next_action='SURVEYOR_START'
        elif case['status']=='IN_PROGRESS':next_action='SURVEYOR_SUBMIT_EVIDENCE'
        elif case['status']=='SUBMITTED_FOR_VERIFICATION':next_action='ENGINEER_VERIFY_SOURCE'
        elif case['status'] in finished:next_action='NONE_DEMO_CLOSED'
        else:next_action='REVIEW_STATE'
        item={**case,'overdue':overdue,'sla_state':('UNASSIGNED' if not assigned else 'DEMO_CLOSED' if case['status'] in finished else 'OVERDUE' if overdue else 'ON_TIME'),
              'acknowledgment_hours':ack_hours,'first_response_hours':response_hours,
              'evidence_submissions':len(evidence),'latest_evidence_reference':evidence[-1]['evidence_reference'] if evidence else '',
              'source_revision_verified':False,'next_action':next_action,'event_count':len(timeline)}
        output.append(item)
    return output

@router.get('/status')
def status():
    return {'module':'Stage 13 Response Monitoring','mode':'read_only','notifications_sent':False,
            'authenticated_identities':False,'evidence_source_verified':False,'approval_authority':False,
            'notice':'Metrics are derived from Stage 10 local demonstration events; not verified employee performance or official EEP decisions.'}

@router.get('/cases')
def cases():return report()

@router.get('/summary')
def summary():
    rows=report()
    acknowledgments=[r['acknowledgment_hours'] for r in rows if r['acknowledgment_hours'] is not None]
    return {'total_cases':len(rows),'unassigned':sum(r['sla_state']=='UNASSIGNED' for r in rows),
            'overdue':sum(r['overdue'] for r in rows),'awaiting_engineer_verification':sum(r['status']=='SUBMITTED_FOR_VERIFICATION' for r in rows),
            'with_evidence_reference':sum(r['evidence_submissions']>0 for r in rows),
            'by_next_action':dict(Counter(r['next_action'] for r in rows)),
            'average_acknowledgment_hours':round(sum(acknowledgments)/len(acknowledgments),2) if acknowledgments else None,
            'demo_only':True,'source_evidence_verification':False}

@router.get('/export.csv')
def export():
    data=report();columns=['case_id','asset_code','substation','rule_code','category','priority','status','surveyor','team','assigned_at','due_at','sla_state','acknowledgment_hours','first_response_hours','evidence_submissions','latest_evidence_reference','next_action']
    buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=columns,extrasaction='ignore');w.writeheader();w.writerows(data)
    return StreamingResponse(iter([buf.getvalue().encode('utf-8-sig')]), media_type='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename="EEP_SEMS_Stage13_Response_Register.csv"','Cache-Control':'no-store'})
