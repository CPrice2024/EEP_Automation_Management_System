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


class PasswordChangeTests(unittest.TestCase):
    def test_change_requires_csrf_and_current_password_and_revokes_sessions(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'isolated.db'
            initialize_test_store(path)
            initialize_test_flows(path)
            admin_id = bootstrap_admin(path, 'admin', 'administrator password')
            app = FastAPI()
            app.include_router(create_auth_router(path, 'https://test.local'))
            origin = {'origin': 'https://test.local'}
            with TestClient(app, base_url='https://test.local') as client:
                credentials = {'username': 'admin', 'password': 'administrator password'}
                self.assertEqual(client.post('/auth/local/login', json=credentials, headers=origin).status_code, 200)
                csrf = client.get('/auth/local/session').json()['csrf_token']
                payload = {'current_password': 'wrong password', 'new_password': 'replacement administrator password'}
                self.assertEqual(client.post('/auth/local/change-password', json=payload, headers=origin).status_code, 403)
                headers = {**origin, 'x-csrf-token': csrf}
                self.assertEqual(client.post('/auth/local/change-password', json=payload, headers=headers).status_code, 400)
                payload['current_password'] = credentials['password']
                self.assertEqual(client.post('/auth/local/change-password', json=payload, headers=headers).status_code, 200)
                self.assertEqual(client.get('/auth/local/session').status_code, 401)
                self.assertEqual(client.post('/auth/local/login', json=credentials, headers=origin).status_code, 401)
                self.assertEqual(client.post('/auth/local/login', json={'username':'admin','password':payload['new_password']}, headers=origin).status_code, 200)
            with closing(sqlite3.connect(path)) as db:
                events = db.execute("SELECT actor_id,target_id FROM auth_event_targets WHERE event_type='PASSWORD_CHANGED'").fetchall()
            self.assertEqual(events, [(admin_id, admin_id)])


if __name__ == '__main__':
    unittest.main()
