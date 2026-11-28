import sys
import tempfile
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import accept_invitation, create_invitation, initialize_test_flows, login
from local_auth.http_prototype import COOKIE, create_auth_router


class AdminReadTests(unittest.TestCase):
    def test_admin_reads_are_paginated_and_support_is_denied(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'isolated.db'
            initialize_test_store(path)
            initialize_test_flows(path)
            bootstrap_admin(path, 'admin', 'administrator password')
            admin = login(path, 'admin', 'administrator password')
            _, invitation = create_invitation(path, admin, 'support')
            accept_invitation(path, invitation, 'support user password')
            support = login(path, 'support', 'support user password')
            app = FastAPI()
            app.include_router(create_auth_router(path, 'https://test.local'))
            with TestClient(app, base_url='https://test.local') as client:
                for endpoint in ('/auth/local/accounts', '/auth/local/audit'):
                    self.assertEqual(client.get(endpoint).status_code, 401)
                client.cookies.set(COOKIE, support)
                for endpoint in ('/auth/local/accounts', '/auth/local/audit'):
                    self.assertEqual(client.get(endpoint).status_code, 403)
                client.cookies.set(COOKIE, admin)
                response = client.get('/auth/local/accounts?limit=1&offset=0')
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers['cache-control'], 'no-store')
                self.assertEqual(response.json()['total'], 2)
                self.assertEqual(len(response.json()['items']), 1)
                self.assertNotIn('password_hash', response.text)
                self.assertNotIn(invitation, response.text)
                self.assertEqual(client.get('/auth/local/accounts?limit=101').status_code, 422)
                audit = client.get('/auth/local/audit')
                self.assertEqual(audit.status_code, 200)
                self.assertTrue(audit.json()['security_events'])
                self.assertTrue(audit.json()['target_events'])
                for secret in (admin, support, invitation, 'support user password'):
                    self.assertNotIn(secret, audit.text)


if __name__ == '__main__':
    unittest.main()
