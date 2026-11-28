import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import accept_invitation, create_invitation, initialize_test_flows, login
from local_auth.http_prototype import csrf_for_session
from local_auth.mvp_preview import create_preview
from local_auth.mvp_sample import create_sample
from local_auth.scoped_dispatch import assign_case_scope, assign_staff_scope, create_scope, grant_scope, initialize_test_scopes, revoke_scope


class TaskProgressTests(unittest.TestCase):
    def test_sample_workflow_requires_scope_and_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); auth = root / 'auth.db'; data = root / 'sample.db'; static = root / 'dist'
            static.mkdir(); (static / 'index.html').write_text('test')
            initialize_test_store(auth); initialize_test_flows(auth); initialize_test_scopes(auth)
            bootstrap_admin(auth, 'admin', 'administrator password')
            admin = login(auth, 'admin', 'administrator password')
            user, invitation = create_invitation(auth, admin, 'support')
            accept_invitation(auth, invitation, 'support user password')
            support = login(auth, 'support', 'support user password')
            create_sample(data)
            task = '33333333-3333-4333-8333-333333333333'
            case = '11111111-1111-4111-8111-111111111111'
            staff = '22222222-2222-4222-8222-222222222222'
            scope = create_scope(auth, admin, 'TEAM', 'Sample')
            grant_scope(auth, admin, user, scope)
            assign_staff_scope(auth, data, admin, staff, scope)
            origin = 'https://127.0.0.1:8443'
            headers = {'origin':origin, 'x-csrf-token':csrf_for_session(support)}
            app = create_preview(auth, data, static, origin, assignment_demo=True)
            with TestClient(app, base_url=origin) as client:
                body = {'task_id':task, 'action':'ACKNOWLEDGE'}
                self.assertEqual(client.post('/api/preview/task-progress', json=body, headers=headers).status_code, 401)
                client.cookies.set('__Host-eep_session', support)
                self.assertEqual(client.post('/api/preview/task-progress', json=body, headers={'origin':origin}).status_code, 403)
                self.assertEqual(client.post('/api/preview/task-progress', json=body, headers=headers).status_code, 403)
                assign_case_scope(auth, data, admin, case, scope)
                self.assertEqual(client.post('/api/preview/task-progress', json={**body, 'actor':'forged'}, headers=headers).status_code, 422)
                self.assertEqual(client.post('/api/preview/task-progress', json={**body, 'action':'START'}, headers=headers).status_code, 409)
                with closing(sqlite3.connect(data)) as db, db:
                    db.execute("CREATE TRIGGER fail_event BEFORE INSERT ON sems_dispatch_events BEGIN SELECT RAISE(ABORT, 'failure'); END")
                self.assertEqual(client.post('/api/preview/task-progress', json=body, headers=headers).status_code, 503)
                with closing(sqlite3.connect(data)) as db, db:
                    self.assertEqual(db.execute('SELECT task_status FROM sems_dispatch_tasks WHERE task_id=?', (task,)).fetchone()[0], 'ASSIGNED')
                    self.assertEqual(db.execute('SELECT status FROM sems_dispatch_cases WHERE case_id=?', (case,)).fetchone()[0], 'ASSIGNED')
                    db.execute('DROP TRIGGER fail_event')
                for action, expected in [('ACKNOWLEDGE','ACKNOWLEDGED'), ('START','IN_PROGRESS')]:
                    response = client.post('/api/preview/task-progress', json={'task_id':task,'action':action}, headers=headers)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.json()['status'], expected)
                self.assertEqual(client.post('/api/preview/task-progress', json={'task_id':task,'action':'HOLD'}, headers=headers).status_code, 409)
                held = client.post('/api/preview/task-progress', json={'task_id':task,'action':'HOLD','note':'Weather delay'}, headers=headers)
                self.assertEqual(held.json()['status'], 'ON_HOLD')
                self.assertEqual(client.post('/api/preview/task-progress', json={'task_id':task,'action':'SUBMIT','evidence':'x'}, headers=headers).status_code, 409)
                resumed = client.post('/api/preview/task-progress', json={'task_id':task,'action':'RESUME','note':'Weather cleared'}, headers=headers)
                self.assertEqual(resumed.json()['status'], 'IN_PROGRESS')
                self.assertEqual(client.post('/api/preview/task-progress', json={'task_id':task,'action':'SUBMIT'}, headers=headers).status_code, 409)
                self.assertEqual(client.post('/api/preview/task-progress', json={'task_id':task,'action':'DEMO_VERIFY_CLOSE'}, headers=headers).status_code, 422)
                response = client.post('/api/preview/task-progress', json={'task_id':task,'action':'SUBMIT','evidence':'sample evidence'}, headers=headers)
                self.assertEqual(response.json()['status'], 'SUBMITTED_FOR_VERIFICATION')
                self.assertEqual(response.headers['cache-control'], 'no-store')
                other = '55555555-5555-4555-8555-555555555555'
                assign_case_scope(auth, data, admin, other, scope)
                assigned = client.post('/api/preview/assignments', json={
                    'case_id':other,'surveyor_id':staff,
                    'due_at':(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()}, headers=headers)
                self.assertEqual(assigned.status_code, 201)
                other_task = assigned.json()['task_id']
                self.assertEqual(client.post('/api/preview/task-progress', json={'task_id':other_task,'action':'CANCEL'}, headers=headers).status_code, 409)
                cancelled = client.post('/api/preview/task-progress', json={'task_id':other_task,'action':'CANCEL','note':'Duplicate sample'}, headers=headers)
                self.assertEqual(cancelled.json()['status'], 'CANCELLED')
                self.assertEqual(client.get('/api/secure-dispatch/tasks', params={'status':'CANCELLED'}).json()['total'], 1)
                with closing(sqlite3.connect(data)) as db, db:
                    db.execute("UPDATE sems_dispatch_tasks SET due_at='2000-01-01' WHERE task_id=?", (other_task,))
                self.assertEqual(client.get('/api/secure-dispatch/tasks', params={'status':'CANCELLED','overdue':'true'}).json()['total'], 0)
                self.assertEqual(client.post('/api/preview/task-progress', json={'task_id':other_task,'action':'START'}, headers=headers).status_code, 409)
                revoke_scope(auth, admin, user, scope)
                self.assertEqual(client.post('/api/preview/task-progress', json=body, headers=headers).status_code, 403)
            with closing(sqlite3.connect(data)) as db:
                events = db.execute("SELECT actor,event_type,evidence_reference FROM sems_dispatch_events WHERE case_id=? AND actor=? ORDER BY rowid", (case,user)).fetchall()
                self.assertEqual(events, [(user,'ACKNOWLEDGE',''), (user,'START',''), (user,'HOLD',''), (user,'RESUME',''), (user,'SUBMIT','sample evidence')])
                self.assertEqual(db.execute("SELECT note FROM sems_dispatch_events WHERE case_id=? AND event_type='CANCEL'", (other,)).fetchone()[0], 'Duplicate sample')
            default = create_preview(auth, data, static, origin)
            with TestClient(default, base_url=origin) as client:
                self.assertEqual(client.post('/api/preview/task-progress', json=body, headers=headers).status_code, 423)


if __name__ == '__main__':
    unittest.main()
