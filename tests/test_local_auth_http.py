import sys
import tempfile
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import initialize_test_flows
from local_auth.http_prototype import create_auth_router


class LocalAuthHTTPTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        path = Path(self.tmp.name) / 'test.db'
        initialize_test_store(path)
        initialize_test_flows(path)
        bootstrap_admin(path, 'admin', 'administrator password')
        app = FastAPI()
        app.include_router(create_auth_router(path, 'https://test.local'))
        self.client = TestClient(app, base_url='https://test.local')
        self.addCleanup(self.client.close)
        self.origin = {'origin': 'https://test.local'}

    def test_cookie_csrf_logout_and_origin(self):
        payload = {'username': 'admin', 'password': 'administrator password'}
        self.assertEqual(self.client.post('/auth/local/login', json=payload).status_code, 403)
        response = self.client.post('/auth/local/login', json=payload, headers=self.origin)
        self.assertEqual(response.status_code, 200)
        cookie = response.headers['set-cookie'].lower()
        self.assertIn('secure', cookie)
        self.assertIn('httponly', cookie)
        self.assertIn('samesite=strict', cookie)
        self.assertNotIn('administrator password', response.text)
        session = self.client.get('/auth/local/session').json()
        self.assertEqual(session['role'], 'ADMIN')
        self.assertEqual(self.client.post('/auth/local/logout', headers=self.origin).status_code, 403)
        headers = {**self.origin, 'x-csrf-token': session['csrf_token']}
        self.assertEqual(self.client.post('/auth/local/logout', headers=headers).status_code, 200)
        self.assertEqual(self.client.get('/auth/local/session').status_code, 401)

    def test_invitation_and_support_authorization(self):
        self.client.post('/auth/local/login', json={'username':'admin','password':'administrator password'}, headers=self.origin)
        csrf = self.client.get('/auth/local/session').json()['csrf_token']
        headers = {**self.origin, 'x-csrf-token': csrf}
        invitation = self.client.post('/auth/local/invitations', json={'username':'support'}, headers=headers)
        self.assertEqual(invitation.status_code, 201)
        payload = {'token': invitation.json()['invitation_token'], 'password':'support user password'}
        self.assertEqual(self.client.post('/auth/local/activate', json=payload, headers=self.origin).status_code, 200)
        self.assertEqual(self.client.post('/auth/local/activate', json=payload, headers=self.origin).status_code, 400)
        self.client.post('/auth/local/logout', headers=headers)
        self.client.post('/auth/local/login', json={'username':'support','password':'support user password'}, headers=self.origin)
        csrf = self.client.get('/auth/local/session').json()['csrf_token']
        denied = self.client.post('/auth/local/invitations', json={'username':'other'}, headers={**self.origin,'x-csrf-token':csrf})
        self.assertEqual(denied.status_code, 403)

    def test_origin_configuration_requires_https(self):
        with self.assertRaises(ValueError):
            create_auth_router(Path('unused'), 'http://test.local')

    def test_reset_requires_csrf_and_cannot_be_replayed(self):
        self.client.post('/auth/local/login', json={'username':'admin','password':'administrator password'}, headers=self.origin)
        headers = {**self.origin, 'x-csrf-token':self.client.get('/auth/local/session').json()['csrf_token']}
        invitation = self.client.post('/auth/local/invitations', json={'username':'support'}, headers=headers).json()
        self.client.post('/auth/local/activate', json={'token':invitation['invitation_token'], 'password':'support user password'}, headers=self.origin)
        url = '/auth/local/accounts/' + invitation['user_id'] + '/reset'
        self.assertEqual(self.client.post(url, headers=self.origin).status_code, 403)
        issued = self.client.post(url, headers=headers)
        self.assertEqual(issued.status_code, 200)
        self.assertEqual(issued.headers['cache-control'], 'no-store')
        payload = {'token':issued.json()['reset_token'], 'password':'new support password'}
        self.assertEqual(self.client.post('/auth/local/reset', json=payload, headers=self.origin).status_code, 200)
        self.assertEqual(self.client.post('/auth/local/reset', json=payload, headers=self.origin).status_code, 400)


if __name__ == '__main__':
    unittest.main()
