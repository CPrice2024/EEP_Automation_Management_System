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
from local_auth.staging_hold import StagingOperationalHold


class StagingHoldTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        path = Path(self.tmp.name) / 'isolated.db'
        initialize_test_store(path)
        initialize_test_flows(path)
        bootstrap_admin(path, 'admin', 'administrator password')
        self.hits = []
        app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
        app.include_router(create_auth_router(path, 'https://test.local'))
        @app.get('/api/submissions')
        def operational():
            self.hits.append('hit')
            return {'unexpected': True}
        self.wrapped = StagingOperationalHold(app)
        self.client = TestClient(self.wrapped, base_url='https://test.local')
        self.addCleanup(self.client.close)

    def test_authentication_works_but_operational_paths_remain_held(self):
        response = self.client.post('/auth/local/login', headers={'origin':'https://test.local'},
                                    json={'username':'admin','password':'administrator password'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get('/auth/local/session').status_code, 200)
        for method, path in [('GET','/api/submissions'), ('POST','/api/submissions'),
                             ('GET','/auth/arcgis/callback'), ('GET','/docs'), ('GET','/')]:
            denied = self.client.request(method, path)
            self.assertEqual(denied.status_code, 423, (method, path))
            self.assertEqual(denied.headers['cache-control'], 'no-store')
        self.assertEqual(self.hits, [])

    def test_no_http_or_unlisted_auth_alias(self):
        with TestClient(self.wrapped, base_url='http://test.local') as client:
            self.assertEqual(client.post('/auth/local/login').status_code, 400)
        self.assertEqual(self.client.get('/auth/local/not-an-endpoint').status_code, 423)
        self.assertEqual(self.client.get('/auth/local/login').status_code, 423)


if __name__ == '__main__':
    unittest.main()
