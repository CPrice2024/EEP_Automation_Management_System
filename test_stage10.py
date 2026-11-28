"""Run from a folder containing relationship_registry.py and stage10_dispatch.py, or set PYTHONPATH accordingly."""
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
import relationship_registry
import stage10_dispatch


def main():
    with tempfile.TemporaryDirectory() as tmp:
        relationship_registry.DB=Path(tmp)/'test.db'
        relationship_registry.initialize()
        with relationship_registry.conn() as db:
            db.execute('''CREATE TABLE submissions (id TEXT PRIMARY KEY,asset_code TEXT,asset_type TEXT,substation TEXT,bay_code TEXT)''')
            db.execute('INSERT INTO submissions VALUES (?,?,?,?,?)',('test-submission','TEST-CB-001','equipment','Demo Kality','BAY-DEMO'))
        app=FastAPI();app.include_router(stage10_dispatch.router)
        client=TestClient(app)
        import os
        old=os.environ.get('STAGE10_DEMO_WRITES')
        try:
            os.environ.pop('STAGE10_DEMO_WRITES',None)
            assert client.post('/api/dispatch/staff',json={'display_name':'Test Surveyor','role':'SURVEYOR'}).status_code==403
            os.environ['STAGE10_DEMO_WRITES']='1'
            staff=client.post('/api/dispatch/staff',json={'display_name':'Test Surveyor','role':'SURVEYOR'});assert staff.status_code==201,staff.text
            sid=staff.json()['staff_id']
            payload={'submission_id':'test-submission','rule_code':'DEMO-GPS-01','title':'Recheck coordinates on site','category':'FIELD_REVISIT','actor':'Demo coordinator'}
            case=client.post('/api/dispatch/cases',json=payload);assert case.status_code==201,case.text
            case_id=case.json()['case_id']
            assert client.post('/api/dispatch/cases',json=payload).status_code==409
            due=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
            ass=client.post(f'/api/dispatch/cases/{case_id}/assign',json={'surveyor_id':sid,'assigned_by':'Demo coordinator','due_at':due})
            assert ass.status_code==200,ass.text
            for action, evidence, note in [('ACKNOWLEDGE','',''),('START','',''),('SUBMIT','mock-attachment-abc','Updated test GPS'),('DEMO_VERIFY_CLOSE','','Demo reviewer checked')]:
                resp=client.post(f'/api/dispatch/cases/{case_id}/transition',json={'action':action,'actor':'Demo user','note':note,'evidence_reference':evidence})
                assert resp.status_code==200,(action,resp.text)
            assert client.get('/api/dispatch/summary').json()['by_status']['DEMO_VERIFIED_CLOSED']==1
            assert len(client.get(f'/api/dispatch/cases/{case_id}/events').json())==6
            assert client.get('/api/dispatch/export.csv').status_code==200
            assert client.post(f'/api/dispatch/cases/{case_id}/transition',json={'action':'START','actor':'Demo user'}).status_code==409
            print('PASS: safety gate, registration, duplicate prevention, assign, workflow, evidence, event log, CSV, invalid transition')
        finally:
            if old is None: os.environ.pop('STAGE10_DEMO_WRITES',None)
            else: os.environ['STAGE10_DEMO_WRITES']=old

if __name__=='__main__': main()
