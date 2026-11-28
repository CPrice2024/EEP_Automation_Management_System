"""Stage 10 EEP-SEMS local demonstration dispatch service.

No ArcGIS edits, no production authentication, no formal engineering approvals.
Writes require STAGE10_DEMO_WRITES=1; endpoints are intended for localhost only.
Uses the existing Stage 6 SQLite connection / path.
"""
import csv
import io
import os
import re
import sqlite3
import uuid
from collections import Counter
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from relationship_registry import conn

router = APIRouter(prefix='/api/dispatch', tags=['Stage 10 - Surveyor Dispatch (DEMO)'])

def utc_now():
    return datetime.now(timezone.utc).isoformat()

def writes_enabled():
    return os.getenv('STAGE10_DEMO_WRITES', '').strip() == '1'

def guard():
    if not writes_enabled():
        raise HTTPException(403, 'Stage 10 demonstration writes disabled. Set STAGE10_DEMO_WRITES=1 only for local testing. No authentication is implemented.')

def db_init():
    with conn() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS sems_dispatch_staff (
            staff_id TEXT PRIMARY KEY, display_name TEXT NOT NULL,
            role TEXT NOT NULL, team TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL, phone TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS sems_dispatch_cases (
            case_id TEXT PRIMARY KEY, submission_id TEXT NOT NULL,
            source_globalid TEXT, source_layer TEXT,
            rule_code TEXT NOT NULL, title TEXT NOT NULL,
            category TEXT NOT NULL, priority TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'OPEN',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            UNIQUE(submission_id, rule_code)
        );
        CREATE TABLE IF NOT EXISTS sems_dispatch_tasks (
            task_id TEXT PRIMARY KEY, case_id TEXT NOT NULL UNIQUE,
            surveyor_id TEXT NOT NULL, assigned_by TEXT NOT NULL,
            assigned_at TEXT NOT NULL, due_at TEXT NOT NULL,
            task_status TEXT NOT NULL, response_channel TEXT NOT NULL DEFAULT 'PORTAL',
            updated_at TEXT NOT NULL,
            FOREIGN KEY(case_id) REFERENCES sems_dispatch_cases(case_id),
            FOREIGN KEY(surveyor_id) REFERENCES sems_dispatch_staff(staff_id)
        );
        CREATE TABLE IF NOT EXISTS sems_dispatch_events (
            event_id TEXT PRIMARY KEY, case_id TEXT NOT NULL,
            task_id TEXT, actor TEXT NOT NULL, event_type TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '', evidence_reference TEXT NOT NULL DEFAULT '',
            event_at TEXT NOT NULL,
            FOREIGN KEY(case_id) REFERENCES sems_dispatch_cases(case_id)
        );
        CREATE INDEX IF NOT EXISTS idx_dispatch_case_state ON sems_dispatch_cases(status);
        CREATE INDEX IF NOT EXISTS idx_dispatch_assignee ON sems_dispatch_tasks(surveyor_id);
        ''')

class StaffIn(BaseModel):
    display_name: str = Field(min_length=2,max_length=100)
    role: Literal['SURVEYOR','SUPERVISOR','ENGINEER','DATA_STEWARD']
    team: str = Field(default='',max_length=80)
    phone: str = Field(default='', max_length=30)

class CaseIn(BaseModel):
    submission_id: str = Field(min_length=1,max_length=100)
    rule_code: str = Field(min_length=2,max_length=70)
    title: str = Field(min_length=6,max_length=240)
    category: Literal['FIELD_REVISIT','DESK_REVIEW','REFERENCE_REVIEW']
    priority: Literal['LOW','MEDIUM','HIGH','CRITICAL'] = 'MEDIUM'
    source_globalid: str = Field(default='', max_length=100)
    source_layer: str = Field(default='', max_length=100)
    actor: str = Field(default='Demo dispatcher', min_length=2,max_length=100)

class AssignIn(BaseModel):
    surveyor_id: str
    assigned_by: str = Field(min_length=2,max_length=100)
    due_at: datetime
    response_channel: Literal['PORTAL','PHONE','EMAIL','FIELD_COORDINATION'] = 'PORTAL'
    note: str = Field(default='',max_length=800)

class TransitionIn(BaseModel):
    action: Literal['ACKNOWLEDGE','START','SUBMIT','RETURN_FOR_REWORK','DEMO_VERIFY_CLOSE']
    actor: str = Field(min_length=2,max_length=100)
    note: str = Field(default='',max_length=1200)
    evidence_reference: str = Field(default='',max_length=500)

ALLOWED = {
    'ASSIGNED': {'ACKNOWLEDGE':'ACKNOWLEDGED'},
    'ACKNOWLEDGED': {'START':'IN_PROGRESS'},
    'IN_PROGRESS': {'SUBMIT':'SUBMITTED_FOR_VERIFICATION'},
    'SUBMITTED_FOR_VERIFICATION': {'RETURN_FOR_REWORK':'REWORK_REQUIRED','DEMO_VERIFY_CLOSE':'DEMO_VERIFIED_CLOSED'},
    'REWORK_REQUIRED': {'START':'IN_PROGRESS'},
}

def _event(db, case_id, task_id, actor, typ, note='', evidence=''):
    db.execute('INSERT INTO sems_dispatch_events VALUES (?,?,?,?,?,?,?,?)',
               (str(uuid.uuid4()),case_id,task_id,actor.strip(),typ,note.strip(),evidence.strip(),utc_now()))

def _case_rows(db):
    return [dict(row) for row in db.execute('''
    SELECT c.*,s.asset_code,s.asset_type,s.substation,s.bay_code,
           t.task_id,t.surveyor_id,t.assigned_by,t.due_at,t.response_channel,
           u.display_name AS assignee_name,
           CASE WHEN t.due_at IS NOT NULL AND t.due_at < ? AND
              c.status NOT IN ('DEMO_VERIFIED_CLOSED') THEN 1 ELSE 0 END AS overdue
    FROM sems_dispatch_cases c
    LEFT JOIN submissions s ON s.id=c.submission_id
    LEFT JOIN sems_dispatch_tasks t ON t.case_id=c.case_id
    LEFT JOIN sems_dispatch_staff u ON u.staff_id=t.surveyor_id
    ORDER BY c.created_at DESC''',(utc_now(),)).fetchall()]

@router.get('/status')
def status():
    db_init()
    return {'demo_mode':True,'writes_enabled':writes_enabled(), 'authenticated':False,
            'formal_engineering_approval':False,'arcgis_writeback':False,
            'notice':'Demo actor names are not verified identities. Do not expose this service publicly or use for official EEP dispatch.'}

@router.get('/staff')
def staff():
    db_init()
    with conn() as db:
        return [dict(r) for r in db.execute('SELECT * FROM sems_dispatch_staff ORDER BY display_name')]

@router.post('/staff',status_code=201)
def create_staff(payload: StaffIn):
    guard(); db_init()
    phone = payload.phone.strip()
    if phone and (not re.fullmatch(r'\+?[0-9 ()-]+', phone) or not 7 <= sum(ch.isdigit() for ch in phone) <= 15):
        raise HTTPException(422, 'Enter a phone number with 7 to 15 digits')
    with conn() as db:
        has_phone = any(row['name'] == 'phone' for row in db.execute('PRAGMA table_info(sems_dispatch_staff)'))
        if phone and not has_phone:
            raise HTTPException(409, 'Phone storage is not available until the database schema is approved and updated')
        record={'staff_id':str(uuid.uuid4()),'display_name':payload.display_name.strip(),
                'role':payload.role,'team':payload.team.strip(),'active':1,'created_at':utc_now(), 'phone':phone}
        columns = 'staff_id,display_name,role,team,active,created_at' + (',phone' if has_phone else '')
        values = ':staff_id,:display_name,:role,:team,:active,:created_at' + (',:phone' if has_phone else '')
        db.execute(f'INSERT INTO sems_dispatch_staff ({columns}) VALUES ({values})', record)
    return record

@router.get('/cases')
def cases():
    db_init()
    with conn() as db:
        return _case_rows(db)

@router.post('/cases',status_code=201)
def create_case(payload: CaseIn):
    guard(); db_init()
    with conn() as db:
        existing_asset=db.execute('SELECT id FROM submissions WHERE id=?',(payload.submission_id,)).fetchone()
        if not existing_asset:
            raise HTTPException(404,'Source submission not found')
        existing=db.execute('SELECT case_id FROM sems_dispatch_cases WHERE submission_id=? AND rule_code=?',
                (payload.submission_id,payload.rule_code.strip())).fetchone()
        if existing:
            raise HTTPException(409,f'Case already exists for this asset and rule: {existing["case_id"]}')
        case_id=str(uuid.uuid4()); ts=utc_now()
        db.execute('''INSERT INTO sems_dispatch_cases
         (case_id,submission_id,source_globalid,source_layer,rule_code,title,category,priority,status,created_at,updated_at)
         VALUES (?,?,?,?,?,?,?,?,?,?,?)''',
         (case_id,payload.submission_id,payload.source_globalid.strip(),payload.source_layer.strip(),
          payload.rule_code.strip(),payload.title.strip(),payload.category,payload.priority,'OPEN',ts,ts))
        _event(db,case_id,None,payload.actor,'CASE_CREATED',payload.title)
    return {'case_id':case_id,'status':'OPEN','notice':'Planning case only; not a dispatched task'}

@router.post('/cases/{case_id}/assign')
def assign(case_id:str,payload:AssignIn):
    guard(); db_init()
    if payload.due_at.tzinfo is None or payload.due_at.utcoffset() is None:
        raise HTTPException(422,'due_at must include a timezone offset (e.g. +03:00 or Z)')
    if payload.due_at.astimezone(timezone.utc) <= datetime.now(timezone.utc):
        raise HTTPException(422,'due_at must be a future date and time')
    with conn() as db:
        row=db.execute('SELECT * FROM sems_dispatch_cases WHERE case_id=?',(case_id,)).fetchone()
        if not row: raise HTTPException(404,'Case not found')
        if row['status']!='OPEN': raise HTTPException(409,'Only OPEN cases can be assigned in this demo')
        p=db.execute('SELECT * FROM sems_dispatch_staff WHERE staff_id=? AND active=1',(payload.surveyor_id,)).fetchone()
        if not p or p['role']!='SURVEYOR': raise HTTPException(422,'Select an active registered SURVEYOR')
        ts=utc_now(); task_id=str(uuid.uuid4())
        db.execute('''INSERT INTO sems_dispatch_tasks
          (task_id,case_id,surveyor_id,assigned_by,assigned_at,due_at,task_status,response_channel,updated_at)
          VALUES(?,?,?,?,?,?,?,?,?)''',
          (task_id,case_id,payload.surveyor_id,payload.assigned_by.strip(),ts,
           payload.due_at.astimezone(timezone.utc).isoformat(),'ASSIGNED',payload.response_channel,ts))
        db.execute('UPDATE sems_dispatch_cases SET status=?,updated_at=? WHERE case_id=?',('ASSIGNED',ts,case_id))
        _event(db,case_id,task_id,payload.assigned_by,'ASSIGNED',payload.note)
    return {'case_id':case_id,'task_id':task_id,'status':'ASSIGNED'}

@router.post('/cases/{case_id}/transition')
def transition(case_id:str,payload:TransitionIn):
    guard(); db_init()
    with conn() as db:
        row=db.execute('''SELECT c.status,t.task_id,t.surveyor_id,u.display_name
          FROM sems_dispatch_cases c JOIN sems_dispatch_tasks t ON c.case_id=t.case_id
          JOIN sems_dispatch_staff u ON t.surveyor_id=u.staff_id
          WHERE c.case_id=?''',(case_id,)).fetchone()
        if not row: raise HTTPException(404,'Assigned task not found')
        nxt=ALLOWED.get(row['status'],{}).get(payload.action)
        if not nxt: raise HTTPException(409,f'Action {payload.action} not valid from {row["status"]}')
        if payload.action=='SUBMIT' and not payload.evidence_reference.strip():
            raise HTTPException(422,'Evidence or corrected ArcGIS source reference is required')
        if payload.action in {'RETURN_FOR_REWORK','DEMO_VERIFY_CLOSE'} and not payload.note.strip():
            raise HTTPException(422,'An engineering review reason is required')
        # Actor names are unverified in this demo. Do not assert role separation or official authorization.
        ts=utc_now()
        db.execute('UPDATE sems_dispatch_cases SET status=?,updated_at=? WHERE case_id=?',(nxt,ts,case_id))
        db.execute('UPDATE sems_dispatch_tasks SET task_status=?,updated_at=? WHERE case_id=?',(nxt,ts,case_id))
        _event(db,case_id,row['task_id'],payload.actor,payload.action,payload.note,payload.evidence_reference)
    return {'case_id':case_id,'status':nxt,'formal_engineering_approval':False}

@router.get('/cases/{case_id}/events')
def events(case_id:str):
    db_init()
    with conn() as db:
        if not db.execute('SELECT 1 FROM sems_dispatch_cases WHERE case_id=?',(case_id,)).fetchone():
            raise HTTPException(404,'Case not found')
        return [dict(r) for r in db.execute('SELECT * FROM sems_dispatch_events WHERE case_id=? ORDER BY event_at,event_id',(case_id,))]

@router.get('/summary')
def summary():
    db_init()
    with conn() as db:
        rows=_case_rows(db)
    return {'total_cases':len(rows),'by_status':dict(Counter(r['status'] for r in rows)),
            'overdue':sum(r['overdue'] for r in rows),
            'unassigned':sum(r['task_id'] is None for r in rows),
            'assigned_to':dict(Counter(r['assignee_name'] for r in rows if r['assignee_name'])),
            'demo_only':True,'notice':'Response metrics are demonstration data, not verified staff performance.'}

@router.get('/export.csv')
def export_csv():
    db_init()
    with conn() as db: rows=_case_rows(db)
    columns=['case_id','asset_code','asset_type','substation','bay_code','rule_code','title','category',
             'priority','status','assignee_name','assigned_by','due_at','overdue','response_channel','source_globalid','source_layer','created_at','updated_at']
    buffer=io.StringIO(); writer=csv.DictWriter(buffer,fieldnames=columns,extrasaction='ignore')
    writer.writeheader(); writer.writerows(rows)
    return StreamingResponse(iter([buffer.getvalue().encode('utf-8-sig')]),media_type='text/csv; charset=utf-8',
      headers={'Content-Disposition':'attachment; filename="EEP_SEMS_Stage10_Dispatch_Cases.csv"','Cache-Control':'no-store'})
