"""Stage 2 integration with copied code and synthetic data only."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / 'backend'
MODULES = ('main.py', 'staging_security.py', 'arcgis_oauth.py', 'relationship_registry.py',
           'stage7_reporting.py', 'stage8_governance.py', 'stage9_acceptance.py',
           'stage10_dispatch.py', 'stage12_routing.py', 'stage13_response.py',
           'stage14_fieldmap.py', 'addis_reference_api.py', 'stage_reconciliation.py')

CHILD = r'''
import hashlib
import os
import sqlite3
import threading
from contextlib import closing
from pathlib import Path
import requests
from fastapi.testclient import TestClient

def no_network(*args, **kwargs):
    raise AssertionError('Unexpected external request')
requests.post = no_network
data = Path('eep_sems.db').resolve()
auth = Path('synthetic_auth.db').resolve()
case_a = '11111111-1111-4111-8111-111111111111'
case_b = '22222222-2222-4222-8222-222222222222'
case_c = '33333333-3333-4333-8333-333333333333'
staff_a = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
staff_b = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'
with closing(sqlite3.connect(data)) as db, db:
    db.execute("""CREATE TABLE sems_dispatch_cases(case_id TEXT PRIMARY KEY,submission_id TEXT,
        rule_code TEXT,title TEXT,category TEXT,priority TEXT,status TEXT,created_at TEXT,updated_at TEXT)""")
    db.executemany('INSERT INTO sems_dispatch_cases VALUES (?,?,?,?,?,?,?,?,?)', [
        (case_a,'asset-a','QC-A','A','DESK_REVIEW','LOW','OPEN','2026-01-01','2026-01-01'),
        (case_b,'asset-b','QC-B','B','DESK_REVIEW','LOW','OPEN','2026-01-01','2026-01-01'),
        (case_c,'asset-c','QC-C','C','DESK_REVIEW','LOW','OPEN','2026-01-01','2026-01-01')])
    db.execute('CREATE TABLE sems_dispatch_staff(staff_id TEXT PRIMARY KEY,display_name TEXT,role TEXT,team TEXT,active INTEGER,created_at TEXT)')
    db.executemany('INSERT INTO sems_dispatch_staff VALUES (?,?,?,?,?,?)', [
        (staff_a,'Surveyor A','SURVEYOR','not an authorization source',1,'2026-01-01'),
        (staff_b,'Surveyor B','SURVEYOR','not an authorization source',1,'2026-01-01')])
    db.execute("""CREATE TABLE sems_dispatch_tasks(task_id TEXT PRIMARY KEY,case_id TEXT,surveyor_id TEXT,
        assigned_by TEXT,assigned_at TEXT,due_at TEXT,task_status TEXT,response_channel TEXT,updated_at TEXT)""")
    db.executemany('INSERT INTO sems_dispatch_tasks VALUES (?,?,?,?,?,?,?,?,?)', [
        ('task-a',case_a,staff_a,'unverified','2026-01-01','2026-02-01','ASSIGNED','PORTAL','2026-01-01'),
        ('task-b',case_b,staff_b,'unverified','2026-01-01','2026-02-01','ASSIGNED','PORTAL','2026-01-01'),
        ('task-mixed',case_a,staff_b,'unverified','2026-01-01','2026-02-01','ASSIGNED','PORTAL','2026-01-01')])
    db.execute('CREATE TABLE sems_dispatch_events(event_id TEXT PRIMARY KEY,case_id TEXT,event_type TEXT,actor TEXT,note TEXT,evidence_reference TEXT,event_at TEXT)')
    db.executemany('INSERT INTO sems_dispatch_events VALUES (?,?,?,?,?,?,?)', [
        ('event-a',case_a,'SUBMIT','unverified actor','','','2026-01-01'),
        ('event-b',case_b,'SUBMIT','unverified actor','','','2026-01-01')])
before = hashlib.sha256(data.read_bytes()).hexdigest()
from local_auth.bootstrap import initialize_test_store, bootstrap_admin
from local_auth.flows import initialize_test_flows, login, create_invitation, accept_invitation
from local_auth.scoped_dispatch import initialize_test_scopes
initialize_test_store(auth)
initialize_test_flows(auth)
initialize_test_scopes(auth)
bootstrap_admin(auth, 'admin', 'administrator password')
admin = login(auth, 'admin', 'administrator password')
user, invitation = create_invitation(auth, admin, 'support')
accept_invitation(auth, invitation, 'support user password')
os.environ['EEP_STAGE2_AUTH_DB'] = str(auth)
os.environ['EEP_STAGE2_ORIGIN'] = 'https://test.local'
import main
assert hashlib.sha256(data.read_bytes()).hexdigest() == before
with TestClient(main.app, base_url='https://test.local') as client:
    assert not any(t.name == 'ArcGIS-demo-poller' for t in threading.enumerate())
    assert client.get('/api/secure-dispatch/cases').status_code == 401
    origin = {'origin':'https://test.local'}
    assert client.post('/auth/local/login', headers=origin,
        json={'username':'admin','password':'administrator password'}).status_code == 200
    csrf = client.get('/auth/local/session').json()['csrf_token']
    headers = {**origin, 'x-csrf-token':csrf}
    assert client.post('/api/secure-dispatch/scopes', headers=origin,
        json={'kind':'TEAM','label':'Synthetic team'}).status_code == 403
    team_response = client.post('/api/secure-dispatch/scopes', headers=headers,
        json={'kind':'TEAM','label':'Synthetic team'})
    assert team_response.status_code == 201, team_response.status_code
    team = team_response.json()['scope_id']
    other = client.post('/api/secure-dispatch/scopes', headers=headers,
        json={'kind':'REGION','label':'Synthetic other region'}).json()['scope_id']
    grant_url = f'/api/secure-dispatch/scopes/{team}/grants/{user}'
    assert client.post(grant_url, headers=headers).status_code == 200
    assert client.delete(grant_url, headers=headers).status_code == 200
    assert client.post(grant_url, headers=headers).status_code == 200
    assert client.post(f'/api/secure-dispatch/scopes/{team}/cases/{case_a}', headers=headers).status_code == 200
    assert client.post(f'/api/secure-dispatch/scopes/{other}/cases/{case_b}', headers=headers).status_code == 200
    assert client.post(f'/api/secure-dispatch/scopes/{team}/surveyors/{staff_a}', headers=headers).status_code == 200
    assert client.post(f'/api/secure-dispatch/scopes/{other}/surveyors/{staff_b}', headers=headers).status_code == 200
    assert client.get('/api/secure-dispatch/scopes').json()['total'] == 2
    assert client.get(f'/api/secure-dispatch/scopes/{team}/grants').json()['items'] == [user]
    assert client.get(f'/api/secure-dispatch/scopes/{team}/cases').json()['items'] == [case_a]
    assert client.get(f'/api/secure-dispatch/scopes/{team}/surveyors').json()['items'] == [staff_a]
    assert client.post('/auth/local/logout', headers=headers).status_code == 200
    assert client.post('/auth/local/login', headers={'origin':'https://test.local'},
        json={'username':'support','password':'support user password'}).status_code == 200
    response = client.get('/api/secure-dispatch/cases', headers={'x-role':'ADMIN'})
    assert response.status_code == 200, response.status_code
    assert response.json()['total'] == 1 and response.json()['items'][0]['case_id'] == case_a
    surveyors = client.get('/api/secure-dispatch/surveyors')
    assert surveyors.status_code == 200 and [r['staff_id'] for r in surveyors.json()['items']] == [staff_a]
    tasks = client.get('/api/secure-dispatch/tasks', headers={'x-role':'ADMIN'})
    assert tasks.status_code == 200 and [r['task_id'] for r in tasks.json()['items']] == ['task-a']
    assert tasks.json()['actor_identities_verified'] is False
    history = client.get(f'/api/secure-dispatch/cases/{case_a}/events')
    assert history.status_code == 200 and history.json()['actor_identities_verified'] is False
    assert client.get(f'/api/secure-dispatch/cases/{case_b}/events').status_code == 404
    assert client.get('/api/secure-dispatch/scopes').status_code == 403
    assert client.get(f'/api/secure-dispatch/scopes/{team}/grants').status_code == 403
    support_csrf = client.get('/auth/local/session').json()['csrf_token']
    assert client.post(grant_url, headers={**origin,'x-csrf-token':support_csrf}).status_code == 403
    assert client.get('/api/dispatch/cases').status_code == 423
    assert client.post('/api/dispatch/cases').status_code == 423
    assert client.post('/api/submissions/synthetic/review').status_code == 423
    assert client.get('/auth/local/accounts').status_code == 403
    assert hashlib.sha256(data.read_bytes()).hexdigest() == before
print('Staging authentication and scoped case access passed')
'''


class ScopedStagingIntegrationTests(unittest.TestCase):
    def test_scoped_authentication_in_copied_real_app(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            for name in MODULES:
                shutil.copyfile(BACKEND / name, target / name)
            (target / 'local_auth').mkdir()
            for source in (BACKEND / 'local_auth').glob('*.py'):
                shutil.copyfile(source, target / 'local_auth' / source.name)
            env = {key: value for key, value in os.environ.items()
                   if not key.upper().startswith(('ARCGIS_', 'EEP_', 'STAGE10_'))}
            env.update(EEP_STAGE2_HOLD='1', STAGE10_DEMO_WRITES='1', PYTHONDONTWRITEBYTECODE='1')
            env['PYTHONPATH'] = os.pathsep.join([str(target), str(ROOT / 'auth_test_deps'), str(ROOT / 'test_deps')])
            result = subprocess.run([sys.executable, '-B', '-c', CHILD], cwd=target, env=env,
                                    capture_output=True, text=True, timeout=90)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('scoped case access passed', result.stdout)


if __name__ == '__main__':
    unittest.main()
