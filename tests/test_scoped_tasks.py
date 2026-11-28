import hashlib
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import accept_invitation, create_invitation, initialize_test_flows, login
from local_auth.http_prototype import COOKIE
from local_auth.scoped_dispatch import (assign_case_scope, assign_staff_scope, create_scope,
    create_scoped_dispatch_router, grant_scope, initialize_test_scopes, revoke_scope)
from local_auth.staging_hold import StagingOperationalHold


class ScopedTaskTests(unittest.TestCase):
    def test_tasks_require_one_shared_scope_and_revoke_immediately(self):
        with tempfile.TemporaryDirectory() as tmp:
            auth, data = Path(tmp) / 'auth.db', Path(tmp) / 'data.db'
            initialize_test_store(auth)
            initialize_test_flows(auth)
            initialize_test_scopes(auth)
            bootstrap_admin(auth, 'admin', 'administrator password')
            admin = login(auth, 'admin', 'administrator password')
            user, invitation = create_invitation(auth, admin, 'support')
            accept_invitation(auth, invitation, 'support user password')
            support = login(auth, 'support', 'support user password')
            with closing(sqlite3.connect(data)) as db, db:
                db.executescript('''
                    CREATE TABLE sems_dispatch_cases(case_id TEXT PRIMARY KEY,title TEXT);
                    CREATE TABLE sems_dispatch_staff(staff_id TEXT PRIMARY KEY,role TEXT);
                    CREATE TABLE sems_dispatch_tasks(task_id TEXT PRIMARY KEY,case_id TEXT,surveyor_id TEXT,
                        assigned_by TEXT,assigned_at TEXT,due_at TEXT,task_status TEXT,response_channel TEXT,updated_at TEXT);
                    INSERT INTO sems_dispatch_cases VALUES ('case-a','Visible title'),('case-b','Hidden title'),('case-c','Other title');
                    INSERT INTO sems_dispatch_staff VALUES ('staff-a','SURVEYOR'),('staff-b','SURVEYOR');
                    INSERT INTO sems_dispatch_tasks VALUES
                        ('task-a','case-a','staff-a','unverified','2026-01-03','2000-02-01','ASSIGNED','PORTAL','2026-01-03'),
                        ('task-b','case-b','staff-b','unverified','2026-01-02','2026-02-01','ASSIGNED','PORTAL','2026-01-02'),
                        ('task-c','case-c','staff-b','unverified','2026-01-01','2999-02-01','ASSIGNED','PORTAL','2026-01-01');
                ''')
            digest = hashlib.sha256(data.read_bytes()).digest()
            a = create_scope(auth, admin, 'TEAM', 'A')
            b = create_scope(auth, admin, 'REGION', 'B')
            grant_scope(auth, admin, user, a)
            grant_scope(auth, admin, user, b)
            assign_case_scope(auth, data, admin, 'case-a', a)
            assign_staff_scope(auth, data, admin, 'staff-a', a)
            assign_case_scope(auth, data, admin, 'case-b', a)
            assign_staff_scope(auth, data, admin, 'staff-b', b)
            assign_case_scope(auth, data, admin, 'case-c', b)
            app = FastAPI()
            app.include_router(create_scoped_dispatch_router(auth, data))
            with TestClient(StagingOperationalHold(app), base_url='https://test.local') as client:
                self.assertEqual(client.get('/api/secure-dispatch/tasks').status_code, 401)
                client.cookies.set(COOKIE, support)
                response = client.get('/api/secure-dispatch/tasks?limit=1', headers={'x-role': 'ADMIN'})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers['cache-control'], 'no-store')
                self.assertFalse(response.json()['actor_identities_verified'])
                self.assertEqual(response.json()['total'], 2)
                self.assertEqual(response.json()['items'][0]['task_id'], 'task-a')
                self.assertEqual(client.get('/api/secure-dispatch/tasks?limit=1&offset=1').json()['items'][0]['task_id'], 'task-c')
                filtered = client.get('/api/secure-dispatch/tasks', params={'surveyor_id': 'staff-b'}).json()
                self.assertEqual([row['task_id'] for row in filtered['items']], ['task-c'])
                self.assertEqual(client.get('/api/secure-dispatch/tasks', params={'surveyor_id': 'missing'}).json()['total'], 0)
                self.assertEqual(client.get('/api/secure-dispatch/tasks', params={'q': 'case-c'}).json()['total'], 1)
                self.assertEqual(client.get('/api/secure-dispatch/tasks', params={'q': 'case-b'}).json()['total'], 0)
                self.assertEqual(client.get('/api/secure-dispatch/tasks', params={'q': 'Visible title'}).json()['total'], 1)
                self.assertEqual(client.get('/api/secure-dispatch/tasks', params={'q': 'Hidden title'}).json()['total'], 0)
                self.assertEqual(client.get('/api/secure-dispatch/tasks', params={'q': '%'}).json()['total'], 0)
                self.assertEqual(client.get('/api/secure-dispatch/tasks', params={'status': 'ASSIGNED'}).json()['total'], 2)
                self.assertEqual(client.get('/api/secure-dispatch/tasks', params={'status': 'IN_PROGRESS'}).json()['total'], 0)
                overdue = client.get('/api/secure-dispatch/tasks', params={'overdue': 'true'}).json()
                self.assertEqual([row['task_id'] for row in overdue['items']], ['task-a'])
                self.assertEqual(client.get('/api/secure-dispatch/tasks', params={'status': 'UNSUPPORTED'}).status_code, 422)
                self.assertEqual(client.post('/api/secure-dispatch/tasks').status_code, 423)
                revoke_scope(auth, admin, user, b)
                self.assertEqual([row['task_id'] for row in client.get('/api/secure-dispatch/tasks').json()['items']], ['task-a'])
                self.assertEqual(client.get('/api/secure-dispatch/tasks', params={'surveyor_id': 'staff-b'}).json()['total'], 0)
                revoke_scope(auth, admin, user, a)
                self.assertEqual(client.get('/api/secure-dispatch/tasks').status_code, 403)
                client.cookies.set(COOKIE, admin)
                self.assertEqual(client.get('/api/secure-dispatch/tasks').json()['total'], 3)
                self.assertEqual(client.get('/api/secure-dispatch/tasks', params={'surveyor_id': 'staff-b'}).json()['total'], 2)
            self.assertEqual(hashlib.sha256(data.read_bytes()).digest(), digest)


if __name__ == '__main__':
    unittest.main()
