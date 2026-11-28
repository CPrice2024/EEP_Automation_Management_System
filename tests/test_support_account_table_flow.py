"""Exercise the account table's password reset sequence on synthetic users."""
import tempfile
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import initialize_test_flows
from local_auth.http_prototype import create_auth_router


class SupportAccountTableFlowTests(unittest.TestCase):
    def test_admin_resets_support_password_and_revokes_old_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'auth.db'
            initialize_test_store(path)
            initialize_test_flows(path)
            bootstrap_admin(path, 'admin', 'sample administrator password')
            app = FastAPI()
            app.include_router(create_auth_router(path, 'https://test.local'))
            origin = {'origin': 'https://test.local'}
            with TestClient(app, base_url='https://test.local') as admin, TestClient(app, base_url='https://test.local') as support:
                self.assertEqual(admin.post('/auth/local/login', headers=origin, json={'username': 'admin', 'password': 'sample administrator password'}).status_code, 200)
                admin_headers = {**origin, 'x-csrf-token': admin.get('/auth/local/session').json()['csrf_token']}
                invitation = admin.post('/auth/local/invitations', headers=admin_headers, json={'username': 'support@example.test'}).json()
                self.assertEqual(admin.post('/auth/local/activate', headers=origin, json={'token': invitation['invitation_token'], 'password': 'sample old password'}).status_code, 200)
                self.assertEqual(support.post('/auth/local/login', headers=origin, json={'username': 'support@example.test', 'password': 'sample old password'}).status_code, 200)
                support_headers = {**origin, 'x-csrf-token': support.get('/auth/local/session').json()['csrf_token']}
                reset_path = f"/auth/local/accounts/{invitation['user_id']}/reset"
                self.assertEqual(support.post(reset_path, headers=support_headers).status_code, 403)
                listing = admin.get('/auth/local/accounts').json()
                self.assertTrue(any(item['username'] == 'support@example.test' for item in listing['items']))
                self.assertNotIn('sample old password', str(listing))
                result = admin.post(reset_path, headers=admin_headers)
                self.assertEqual(result.status_code, 200)
                self.assertEqual(support.get('/auth/local/session').status_code, 401)
                self.assertEqual(admin.post('/auth/local/reset', headers=origin, json={'token': result.json()['reset_token'], 'password': 'sample new password'}).status_code, 200)
                self.assertNotEqual(support.post('/auth/local/login', headers=origin, json={'username': 'support@example.test', 'password': 'sample old password'}).status_code, 200)
                self.assertEqual(support.post('/auth/local/login', headers=origin, json={'username': 'support@example.test', 'password': 'sample new password'}).status_code, 200)


if __name__ == '__main__':
    unittest.main()
