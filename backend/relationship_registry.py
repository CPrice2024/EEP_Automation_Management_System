"""EEP-SEMS Stage 6: DRAFT reference registries and non-mutating relationship screening.

This module does not alter Stage 5 submissions, approval decisions, or ArcGIS state.
No authenticated reviewer exists in the demo; created reference rows are DRAFT only.
"""
from datetime import datetime, timezone
from pathlib import Path
import json
import sqlite3
import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

router = APIRouter(prefix='/api/relationships', tags=['Stage 6 - Reference Registries'])
DB = Path(__file__).with_name('eep_sems.db')

class ClosingConnection(sqlite3.Connection):
    """Preserve SQLite transaction semantics and release the file on exit."""
    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()

def now():
    return datetime.now(timezone.utc).isoformat()

def conn():
    db = sqlite3.connect(DB, timeout=15, factory=ClosingConnection)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA busy_timeout=15000')
    db.execute('PRAGMA foreign_keys=ON')
    return db

def initialize():
    with conn() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS sems_substation_registry (
           substation_guid TEXT PRIMARY KEY,
           substation_code TEXT NOT NULL UNIQUE COLLATE NOCASE,
           name TEXT NOT NULL UNIQUE COLLATE NOCASE,
           eep_region TEXT NOT NULL DEFAULT '',
           reference_status TEXT NOT NULL DEFAULT 'DRAFT' CHECK(reference_status='DRAFT'),
           provenance TEXT NOT NULL DEFAULT 'USER_ENTERED_DEMO',
           created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sems_bay_registry (
           bay_guid TEXT PRIMARY KEY,
           substation_guid TEXT NOT NULL,
           bay_code TEXT NOT NULL COLLATE NOCASE,
           bay_type TEXT NOT NULL,
           voltage_kv REAL,
           reference_status TEXT NOT NULL DEFAULT 'DRAFT' CHECK(reference_status='DRAFT'),
           created_at TEXT NOT NULL,
           FOREIGN KEY (substation_guid) REFERENCES sems_substation_registry(substation_guid),
           UNIQUE(substation_guid, bay_code)
        );
        CREATE TABLE IF NOT EXISTS sems_asset_registry_links (
           submission_id TEXT PRIMARY KEY,
           bay_guid TEXT NOT NULL,
           link_status TEXT NOT NULL DEFAULT 'DRAFT' CHECK(link_status='DRAFT'),
           created_at TEXT NOT NULL,
           FOREIGN KEY (bay_guid) REFERENCES sems_bay_registry(bay_guid)
        );
        CREATE TABLE IF NOT EXISTS sems_asset_relationships (
           relationship_guid TEXT PRIMARY KEY,
           from_asset_guid TEXT NOT NULL,
           to_asset_guid TEXT NOT NULL,
           relationship_type TEXT NOT NULL,
           verification_status TEXT NOT NULL DEFAULT 'DRAFT' CHECK(verification_status='DRAFT'),
           created_at TEXT NOT NULL
        );
        ''')

class SubstationCreate(BaseModel):
    code: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=160)
    eep_region: str = Field(default='', max_length=120)

    @field_validator('code', 'name')
    @classmethod
    def nonplaceholder(cls, v: str):
        v = v.strip()
        if not v or v.lower() in {'string', 'unknown', 'null', 'none', 'n/a'}:
            raise ValueError('Enter a meaningful code/name')
        return v

class BayCreate(BaseModel):
    substation_guid: str
    bay_code: str = Field(min_length=1, max_length=80)
    bay_type: str = Field(pattern=r'^(LINE|TRANSFORMER|BUS_COUPLER|BUS_SECTION|FEEDER|OTHER)$')
    voltage_kv: float | None = Field(default=None, gt=0, le=1200)

    @field_validator('bay_code')
    @classmethod
    def valid_code(cls, v: str):
        if not v.strip() or v.strip().lower() in {'string', 'unknown'}:
            raise ValueError('Invalid bay code')
        return v.strip()

class LinkCreate(BaseModel):
    submission_id: str
    bay_guid: str

@router.get('/registry')
def registry():
    initialize()
    with conn() as db:
        subs = [dict(r) for r in db.execute('SELECT * FROM sems_substation_registry ORDER BY name')]
        bays = [dict(r) for r in db.execute('''SELECT b.*,s.name AS substation_name,s.substation_code
             FROM sems_bay_registry b JOIN sems_substation_registry s USING(substation_guid)
             ORDER BY s.name,b.bay_code''')]
        links = [dict(r) for r in db.execute('''SELECT l.*, b.bay_code, b.substation_guid
             FROM sems_asset_registry_links l JOIN sems_bay_registry b USING(bay_guid)''')]
    return {'substations':subs, 'bays':bays, 'links':links,
            'notice':'All reference entries are DRAFT. This is not the approved EEP registry.'}

@router.post('/substations', status_code=201)
def create_substation(value: SubstationCreate):
    initialize()
    guid = str(uuid.uuid4())
    try:
        with conn() as db:
            db.execute('''INSERT INTO sems_substation_registry
              (substation_guid,substation_code,name,eep_region,created_at) VALUES(?,?,?,?,?)''',
              (guid,value.code,value.name,value.eep_region.strip(),now()))
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, 'Substation code/name already registered') from exc
    return {'substation_guid':guid, 'reference_status':'DRAFT'}

@router.post('/bays', status_code=201)
def create_bay(value: BayCreate):
    initialize()
    guid = str(uuid.uuid4())
    with conn() as db:
        if not db.execute('SELECT 1 FROM sems_substation_registry WHERE substation_guid=?',
                          (value.substation_guid,)).fetchone():
            raise HTTPException(404, 'Parent substation is not registered')
        try:
            db.execute('''INSERT INTO sems_bay_registry
              (bay_guid,substation_guid,bay_code,bay_type,voltage_kv,created_at)
              VALUES(?,?,?,?,?,?)''',
              (guid,value.substation_guid,value.bay_code,value.bay_type,value.voltage_kv,now()))
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409,'Duplicate bay code within this substation') from exc
    return {'bay_guid':guid,'reference_status':'DRAFT'}

@router.post('/links', status_code=201)
def link_asset(value: LinkCreate):
    initialize()
    with conn() as db:
        sub = db.execute('SELECT id,asset_code,substation,bay_code FROM submissions WHERE id=?',
                         (value.submission_id,)).fetchone()
        if not sub:
            raise HTTPException(404, 'Submission does not exist')
        bay = db.execute('''SELECT b.bay_guid,b.bay_code,s.name AS substation_name
            FROM sems_bay_registry b JOIN sems_substation_registry s USING(substation_guid)
            WHERE b.bay_guid=?''',(value.bay_guid,)).fetchone()
        if not bay:
            raise HTTPException(404, 'Bay does not exist')
        if sub['substation'].strip().casefold() != bay['substation_name'].strip().casefold():
            raise HTTPException(409, 'Submission substation does not match selected bay parent')
        if (sub['bay_code'] or '').strip().casefold() != bay['bay_code'].strip().casefold():
            raise HTTPException(409, 'Submission bay code does not match selected bay')
        try:
            db.execute('INSERT INTO sems_asset_registry_links (submission_id,bay_guid,created_at) VALUES(?,?,?)',
                       (value.submission_id,value.bay_guid,now()))
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, 'Submission already has a registry link') from exc
    return {'submission_id': value.submission_id, 'bay_guid': value.bay_guid, 'link_status':'DRAFT'}

def evaluate(db, r):
    """Advisory-only; no effect on Stage 5 QC status or approvals."""
    name = (r['substation'] or '').strip()
    code = (r['bay_code'] or '').strip()
    ss = db.execute('SELECT * FROM sems_substation_registry WHERE name=? COLLATE NOCASE',(name,)).fetchone()
    if ss is None:
        return {'relationship_status':'REFERENCE_DATA_PENDING',
                'messages':['No substation reference record for this name']}
    if not code:
        return {'relationship_status':'RELATIONSHIP_MISMATCH',
                'messages':['Submission does not specify a bay code']}
    bay = db.execute('SELECT * FROM sems_bay_registry WHERE substation_guid=? AND bay_code=? COLLATE NOCASE',
                     (ss['substation_guid'],code)).fetchone()
    if bay is None:
        return {'relationship_status':'REFERENCE_DATA_PENDING',
                'messages':['Bay not registered under selected substation']}
    messages=[]
    if r['voltage_kv'] is not None and bay['voltage_kv'] is not None and abs(r['voltage_kv']-bay['voltage_kv'])>0.001:
        messages.append('Voltage differs from DRAFT bay reference; EEP review required')
    link = db.execute('SELECT bay_guid FROM sems_asset_registry_links WHERE submission_id=?',(r['id'],)).fetchone()
    if link and link['bay_guid'] != bay['bay_guid']:
        return {'relationship_status':'RELATIONSHIP_MISMATCH',
                'messages':['Stored registry link contradicts submission bay code']}
    if not link:
        messages.append('No explicit asset-to-bay link recorded')
    messages.append('Reference and relationship unverified: DRAFT only')
    return {'relationship_status':'REFERENCE_DATA_PENDING','messages':messages,
            'candidate_bay_guid':bay['bay_guid']}

@router.get('/qc-preview')
def qc_preview():
    initialize()
    with conn() as db:
        rows = db.execute('SELECT * FROM submissions ORDER BY created_at DESC').fetchall()
        return [{'submission_id':r['id'],'asset_code':r['asset_code'],
                 'current_qc_status':r['status'],'current_review_status':r['review_status'],
                 **evaluate(db,r)} for r in rows]
