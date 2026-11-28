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


class AuthValidationRedactionTests(unittest.TestCase):
    def test_invalid_passwords_and_codes_are_not_reflected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'isolated.db'
            initialize_test_store(path)
            initialize_test_flows(path)
            app = FastAPI()
            app.include_router(create_auth_router(path, 'https://test.local'))
            with TestClient(app, base_url='https://test.local') as client:
                cases = [
                    ('/auth/local/login', {'username':'admin', 'password':'sensitive-' + 'x' * 1100}, 'sensitive-'),
                    ('/auth/local/recover-admin', {'token':'secret-recovery-code', 'password':'short'}, 'secret-recovery-code'),
                    ('/auth/local/change-password', {'current_password':'private-current', 'new_password':'short'}, 'private-current'),
                ]
                for endpoint, payload, secret in cases:
                    with self.subTest(endpoint=endpoint):
                        response = client.post(endpoint, json=payload, headers={'origin':'https://test.local'})
                        self.assertEqual(response.status_code, 422)
                        self.assertEqual(response.json(), {'detail':'Invalid request'})
                        self.assertEqual(response.headers['cache-control'], 'no-store')
                        self.assertNotIn(secret, response.text)


if __name__ == '__main__':
    unittest.main()
