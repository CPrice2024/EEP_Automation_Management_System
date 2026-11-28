import tempfile
import sqlite3
from contextlib import closing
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


class ScopedAssetTests(unittest.TestCase):
    def test_assets_follow_case_scope_and_revoke(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            auth, data = root / 'auth.db', root / 'sample.db'
            initialize_test_store(auth); initialize_test_flows(auth); initialize_test_scopes(auth)
            bootstrap_admin(auth, 'admin', 'administrator sample password')
            admin = login(auth, 'admin', 'administrator sample password')
            user, invite = create_invitation(auth, admin, 'support')
            accept_invitation(auth, invite, 'support sample password')
            support = login(auth, 'support', 'support sample password')
            create_sample(data)
            with closing(sqlite3.connect(data)) as db, db:
                db.execute("UPDATE submissions SET asset_type='Substation' WHERE id='SAMPLE-ASSET'")
                db.execute("UPDATE submissions SET asset_type='substation' WHERE id='SAMPLE-ASSET-2'")
            scope = create_scope(auth, admin, 'TEAM', 'Sample team')
            grant_scope(auth, admin, user, scope)
            assign_case_scope(auth, data, admin, '11111111-1111-4111-8111-111111111111', scope)
            app = FastAPI()
            app.include_router(create_scoped_dispatch_router(auth, data))
            app.add_middleware(StagingOperationalHold)
            with TestClient(app, base_url='https://test.local') as client:
                self.assertEqual(client.get('/api/secure-dispatch/assets').status_code, 401)
                client.cookies.set(COOKIE, support)
                result = client.get('/api/secure-dispatch/assets')
                self.assertEqual(result.status_code, 200)
                self.assertEqual(result.headers['cache-control'], 'no-store')
                self.assertEqual([item['id'] for item in result.json()['items']], ['SAMPLE-ASSET'])
                self.assertEqual(client.get('/api/secure-dispatch/assets?status=REVIEW_REQUIRED').json()['total'], 1)
                self.assertEqual(client.get('/api/secure-dispatch/assets?status=PASSED').json()['total'], 0)
                filtered = client.get('/api/secure-dispatch/assets?asset_type=substation').json()
                self.assertEqual(filtered['total'], 1)
                self.assertEqual([item['id'] for item in filtered['items']], ['SAMPLE-ASSET'])
                self.assertEqual(client.get('/api/secure-dispatch/assets?asset_type=tower').json()['total'], 0)
                self.assertEqual(client.get('/api/secure-dispatch/assets?asset_type=other').status_code, 422)
                self.assertEqual(client.get('/api/secure-dispatch/assets?status=INVALID').status_code, 422)
                self.assertEqual(client.get('/api/secure-dispatch/assets?limit=0').status_code, 422)
                revoke_scope(auth, admin, user, scope)
                self.assertEqual(client.get('/api/secure-dispatch/assets').status_code, 403)
                client.cookies.set(COOKIE, admin)
                self.assertEqual(client.get('/api/secure-dispatch/assets').json()['total'], 2)
                self.assertEqual(client.get('/api/secure-dispatch/assets?asset_type=substation').json()['total'], 2)


if __name__ == '__main__':
    unittest.main()
