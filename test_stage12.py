"""Run: python test_stage12.py from a Python environment with FastAPI, Pydantic, httpx."""
import os
import sys
import tempfile
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).parent/'backend'))
sys.path.insert(0,str(Path(__file__).parent/'test_deps'))
import relationship_registry
import stage12_routing

def main():
  with tempfile.TemporaryDirectory() as tmp:
    relationship_registry.DB=Path(tmp)/'test.sqlite'
    relationship_registry.initialize()
    with relationship_registry.conn() as db:
      db.execute('''CREATE TABLE submissions (id TEXT PRIMARY KEY,asset_code TEXT,asset_type TEXT,substation TEXT,bay_code TEXT,voltage_kv REAL,latitude REAL,longitude REAL,status TEXT,issues TEXT,review_status TEXT,created_at TEXT,updated_at TEXT)''')
      db.execute('INSERT INTO submissions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',('s1','CB-TEST-1','equipment','Demo Substation','BAY-01',132.,8.9,38.7,'PASSED','[]','APPROVED','2026-01-01','2026-01-01'))
      db.execute('INSERT INTO submissions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',('s2','CB-TEST-2','equipment','Demo Substation',None,132.,0.,0.,'FAILED','["QC-003 Missing coordinates"]','PENDING','2026-01-01','2026-01-01'))
    app=FastAPI();app.include_router(stage12_routing.router)
    cli=TestClient(app)
    os.environ.pop('STAGE10_DEMO_WRITES',None)
    p=cli.get('/api/routing/preview');assert p.status_code==200,p.text
    data=p.json(); assert data['new_candidates']>=2,data
    assert any(c['category']=='REFERENCE_REVIEW' and c['asset_code']=='CB-TEST-1' for c in data['cases'])
    assert any(c['category']=='FIELD_REVISIT' and c['asset_code']=='CB-TEST-2' for c in data['cases'])
    assert cli.post('/api/routing/generate',json={'dry_run':False}).status_code==403
    with relationship_registry.conn() as db: assert db.execute('SELECT COUNT(*) FROM sems_dispatch_cases').fetchone()[0]==0
    assert cli.post('/api/routing/generate',json={'dry_run':True}).json()['would_create']>=2
    os.environ['STAGE10_DEMO_WRITES']='1'
    first=cli.post('/api/routing/generate',json={'dry_run':False});assert first.status_code==200,first.text
    created=first.json()['created_count'];assert created>=2,first.text
    second=cli.post('/api/routing/generate',json={'dry_run':False});assert second.status_code==200 and second.json()['created_count']==0
    assert second.json()['skipped_existing']==created
    with relationship_registry.conn() as db:
      assert db.execute('SELECT COUNT(*) FROM sems_dispatch_cases').fetchone()[0]==created
      assert db.execute("SELECT COUNT(*) FROM sems_dispatch_events WHERE event_type='AUTO_CASE_PLANNED'").fetchone()[0]==created
      assert db.execute('SELECT COUNT(*) FROM sems_dispatch_tasks').fetchone()[0]==0
    assert cli.get('/api/routing/export.csv').status_code==200
    os.environ.pop('STAGE10_DEMO_WRITES',None)
    print('PASS: preview, field-vs-desk classification, write gate, dry run, idempotence, audit, no assignment, CSV')
if __name__=='__main__':main()
