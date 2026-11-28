import tempfile
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import accept_invitation, create_invitation, initialize_test_flows, login
from local_auth.http_prototype import COOKIE
from local_auth.mvp_sample import create_sample
from local_auth.scoped_dispatch import assign_case_scope, create_scope, create_scoped_dispatch_router, grant_scope, initialize_test_scopes, revoke_scope
from local_auth.staging_hold import StagingOperationalHold


class ScopedRelationshipsTests(unittest.TestCase):
    def test_both_assets_must_be_accessible_and_writes_remain_held(self):
        with tempfile.TemporaryDirectory() as directory:
            auth, data = Path(directory) / 'auth.db', Path(directory) / 'data.db'
            initialize_test_store(auth); initialize_test_flows(auth); initialize_test_scopes(auth)
            bootstrap_admin(auth, 'admin', 'administrator sample password')
            admin = login(auth, 'admin', 'administrator sample password')
            user, invite = create_invitation(auth, admin, 'support')
            accept_invitation(auth, invite, 'support sample password')
            support = login(auth, 'support', 'support sample password')
            create_sample(data)
            scope = create_scope(auth, admin, 'TEAM', 'Sample team'); grant_scope(auth, admin, user, scope)
            app = FastAPI(); app.include_router(create_scoped_dispatch_router(auth, data)); app.add_middleware(StagingOperationalHold)
            with TestClient(app, base_url='https://test.local') as client:
                path = '/api/secure-dispatch/asset-relationships'
                self.assertEqual(client.get(path).status_code, 401)
                client.cookies.set(COOKIE, support)
                assign_case_scope(auth, data, admin, '11111111-1111-4111-8111-111111111111', scope)
                self.assertEqual(client.get(path).json()['total'], 0)
                assign_case_scope(auth, data, admin, '55555555-5555-4555-8555-555555555555', scope)
                result = client.get(path)
                self.assertEqual(result.json()['total'], 1)
                self.assertEqual(result.json()['items'][0]['verification_status'], 'DRAFT')
                self.assertEqual(result.headers['cache-control'], 'no-store')
                self.assertEqual(client.post(path).status_code, 423)
                revoke_scope(auth, admin, user, scope)
                self.assertEqual(client.get(path).status_code, 403)
                client.cookies.set(COOKIE, admin)
                self.assertEqual(client.get(path).json()['total'], 1)


if __name__ == '__main__':
    unittest.main()
