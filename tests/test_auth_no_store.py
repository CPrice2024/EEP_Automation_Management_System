import sys
import tempfile
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.bootstrap import initialize_test_store
from local_auth.flows import initialize_test_flows
from local_auth.http_prototype import create_auth_router


class AuthNoStoreTests(unittest.TestCase):
    def test_authentication_errors_are_not_cacheable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'isolated.db'
            initialize_test_store(path)
            initialize_test_flows(path)
            app = FastAPI()
            app.include_router(create_auth_router(path, 'https://test.local'))
            with TestClient(app, base_url='https://test.local') as client:
                origin = {'origin': 'https://test.local'}
                cases = [
                    client.get('/auth/local/session'),
                    client.post('/auth/local/login', json={'username':'admin','password':'example password'}),
                    client.post('/auth/local/login', json={'username':'admin','password':'example password'}, headers=origin),
                    client.post('/auth/local/recover-admin', json={'token':'test','password':'short'}, headers=origin),
                ]
                self.assertEqual([response.status_code for response in cases], [401, 403, 401, 422])
                for response in cases:
                    self.assertEqual(response.headers.get('cache-control'), 'no-store')


if __name__ == '__main__':
    unittest.main()
