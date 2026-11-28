"""Self-contained Stage 14 smoke tests against temporary SQLite fixture."""
import importlib
import sqlite3
import sys
import types
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient
from fastapi import FastAPI

SRC=Path(__file__).parent/'backend'
sys.path.insert(0,str(SRC))

with TemporaryDirectory() as tmp:
    path=Path(tmp)/'fixture.db'
    db=sqlite3.connect(path)
    db.executescript('''
        CREATE TABLE submissions(id TEXT PRIMARY KEY,asset_code TEXT,asset_type TEXT,substation TEXT,bay_code TEXT,latitude REAL,longitude REAL);
        CREATE TABLE sems_dispatch_cases(case_id TEXT,submission_id TEXT,rule_code TEXT,title TEXT,category TEXT,priority TEXT,status TEXT,created_at TEXT,updated_at TEXT,source_globalid TEXT,source_layer TEXT);
        CREATE TABLE sems_dispatch_tasks(task_id TEXT,case_id TEXT,surveyor_id TEXT,due_at TEXT,assigned_at TEXT);
        CREATE TABLE sems_dispatch_staff(staff_id TEXT,display_name TEXT,team TEXT);
        INSERT INTO submissions VALUES ('a','CB-1','equipment','Demo Station','BAY-02',8.99,38.8);
        INSERT INTO submissions VALUES ('b','CB-2','equipment','Demo Station','BAY-03',0,0);
        INSERT INTO sems_dispatch_cases VALUES ('f1','a','QC-GPS','Check GPS','FIELD_REVISIT','HIGH','OPEN','2026-11-25','2026-11-25','','');
        INSERT INTO sems_dispatch_cases VALUES ('f2','b','QC-GPS','Check GPS','FIELD_REVISIT','HIGH','OPEN','2026-11-25','2026-11-25','','');
        INSERT INTO sems_dispatch_cases VALUES ('d1','a','QC-REF','Verify bay','REFERENCE_REVIEW','LOW','OPEN','2026-11-25','2026-11-25','','');
    ''')
    db.commit();db.close()
    registry=types.ModuleType('relationship_registry')
    class ClosingConnection(sqlite3.Connection):
        def __exit__(self, exc_type, exc_value, traceback):
            try:
                return super().__exit__(exc_type, exc_value, traceback)
            finally:
                self.close()
    def conn():
        c=sqlite3.connect(path, factory=ClosingConnection);c.row_factory=sqlite3.Row;return c
    registry.conn=conn
    dispatch=types.ModuleType('stage10_dispatch')
    dispatch.db_init=lambda:None
    sys.modules['relationship_registry']=registry;sys.modules['stage10_dispatch']=dispatch
    module=importlib.import_module('stage14_fieldmap')
    app=FastAPI();app.include_router(module.router)
    client=TestClient(app)
    s=client.get('/api/field-operations/summary').json()
    assert s['total_cases']==3 and s['mapped_field_candidates']==1 and s['unmapped_field_candidates']==1 and s['non_field_review_cases']==1,s
    cases=client.get('/api/field-operations/cases').json()
    assert len(cases)==3 and sum(x['map_eligible'] for x in cases)==1
    geo=client.get('/api/field-operations/geojson').json()
    assert len(geo['features'])==1 and geo['features'][0]['geometry']['coordinates']==[38.8,8.99]
    assert client.get('/api/field-operations/export.csv').status_code==200
    assert client.get('/api/field-operations/status').json()['automatic_dispatch'] is False
    print('Stage 14 backend smoke tests PASS (mapped, unmapped, desk review, GeoJSON, CSV, safeguards)')
