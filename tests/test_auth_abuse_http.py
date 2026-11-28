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


class RedemptionHTTPTests(unittest.TestCase):
    def test_repeated_activation_is_rate_limited(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'isolated.db'
            initialize_test_store(path)
            initialize_test_flows(path)
            app = FastAPI()
            app.include_router(create_auth_router(path, 'https://test.local'))
            with TestClient(app, base_url='https://test.local') as client:
                payload = {'token': 'invalid-token', 'password': 'a sufficiently long password'}
                headers = {'origin': 'https://test.local'}
                for _ in range(5):
                    self.assertEqual(client.post('/auth/local/activate', json=payload, headers=headers).status_code, 400)
                self.assertEqual(client.post('/auth/local/activate', json=payload, headers=headers).status_code, 429)

    def test_missing_limiter_store_denies_redemption(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'isolated.db'
            initialize_test_store(path)
            app = FastAPI()
            app.include_router(create_auth_router(path, 'https://test.local'))
            with TestClient(app, base_url='https://test.local') as client:
                response = client.post('/auth/local/reset', headers={'origin':'https://test.local'},
                                       json={'token':'invalid-token','password':'a sufficiently long password'})
                self.assertEqual(response.status_code, 503)


if __name__ == '__main__':
    unittest.main()
