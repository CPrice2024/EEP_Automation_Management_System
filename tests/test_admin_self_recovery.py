import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import initialize_test_flows
from local_auth.http_prototype import create_auth_router


class AdminRecoveryTests(unittest.TestCase):
    def test_offline_code_recovers_once_and_revokes_sessions(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'isolated.db'
            initialize_test_store(path)
            initialize_test_flows(path)
            admin = bootstrap_admin(path, 'admin', 'administrator password')
            app = FastAPI()
            app.include_router(create_auth_router(path, 'https://test.local'))
            origin = {'origin': 'https://test.local'}
            with TestClient(app, base_url='https://test.local') as client:
                login = {'username': 'admin', 'password': 'administrator password'}
                self.assertEqual(client.post('/auth/local/login', json=login, headers=origin).status_code, 200)
                csrf = client.get('/auth/local/session').json()['csrf_token']
                request = {'current_password': login['password']}
                self.assertEqual(client.post('/auth/local/admin-recovery-code', json=request, headers=origin).status_code, 403)
                issued = client.post('/auth/local/admin-recovery-code', json=request, headers={**origin, 'x-csrf-token':csrf})
                self.assertEqual(issued.status_code, 200)
                self.assertEqual(issued.headers['cache-control'], 'no-store')
                code = issued.json()['recovery_code']
                with closing(sqlite3.connect(path)) as db:
                    stored = db.execute('SELECT token_hash FROM auth_admin_recovery').fetchone()[0]
                self.assertNotEqual(code, stored)
                recover = {'token':code, 'password':'replacement administrator password'}
                self.assertEqual(client.post('/auth/local/recover-admin', json=recover, headers=origin).status_code, 200)
                self.assertEqual(client.get('/auth/local/session').status_code, 401)
                self.assertEqual(client.post('/auth/local/recover-admin', json=recover, headers=origin).status_code, 400)
                self.assertEqual(client.post('/auth/local/login', json={'username':'admin','password':recover['password']}, headers=origin).status_code, 200)
            with closing(sqlite3.connect(path)) as db:
                events = db.execute("SELECT actor_id,target_id,event_type FROM auth_event_targets WHERE event_type LIKE 'ADMIN_%' ORDER BY rowid").fetchall()
            self.assertEqual(events, [(admin, admin, 'ADMIN_RECOVERY_CODE_ISSUED'),
                                      ('RECOVERY_CODE', admin, 'ADMIN_PASSWORD_RECOVERED')])
            self.assertNotIn(code, str(events))


if __name__ == '__main__':
    unittest.main()
