import hashlib
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import accept_invitation, create_invitation, initialize_test_flows, login, logout
from local_auth.http_prototype import COOKIE
from local_auth.scoped_dispatch import create_scope, create_scoped_dispatch_router, grant_scope, initialize_test_scopes, revoke_scope
from local_auth.staging_hold import StagingOperationalHold


class ScopeAuditReadTests(unittest.TestCase):
    def test_admin_only_audit_and_pagination(self):
        with tempfile.TemporaryDirectory() as tmp:
            auth, data = Path(tmp) / 'auth.db', Path(tmp) / 'data.db'
            initialize_test_store(auth); initialize_test_flows(auth); initialize_test_scopes(auth)
            bootstrap_admin(auth, 'admin', 'administrator password')
            admin = login(auth, 'admin', 'administrator password')
            user, invitation = create_invitation(auth, admin, 'support')
            accept_invitation(auth, invitation, 'support user password')
            support = login(auth, 'support', 'support user password')
            scope = create_scope(auth, admin, 'TEAM', 'Synthetic team')
            grant_scope(auth, admin, user, scope)
            revoke_scope(auth, admin, user, scope)
            with closing(sqlite3.connect(data)) as db, db:
                db.execute('CREATE TABLE placeholder(id TEXT)')
            digest = hashlib.sha256(data.read_bytes()).digest()
            app = FastAPI(); app.include_router(create_scoped_dispatch_router(auth, data))
            with TestClient(StagingOperationalHold(app), base_url='https://test.local') as client:
                path = '/api/secure-dispatch/scope-audit'
                self.assertEqual(client.get(path).status_code, 401)
                client.cookies.set(COOKIE, support)
                self.assertEqual(client.get(path, headers={'x-role':'ADMIN'}).status_code, 403)
                client.cookies.set(COOKIE, admin)
                response = client.get(path, params={'limit':1})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers['cache-control'], 'no-store')
                self.assertEqual(response.json()['total'], 3)
                self.assertEqual(len(response.json()['items']), 1)
                items = []
                for offset in range(3):
                    items.extend(client.get(path, params={'limit':1, 'offset':offset}).json()['items'])
                self.assertEqual({item['action'] for item in items}, {'SCOPE_CREATED','SCOPE_GRANTED','SCOPE_REVOKED'})
                self.assertEqual(len({item['id'] for item in items}), 3)
                with closing(sqlite3.connect(auth)) as db:
                    admin_id = db.execute("SELECT id FROM auth_users WHERE role='ADMIN'").fetchone()[0]
                self.assertTrue(all(item['actor_id'] == admin_id for item in items))
                self.assertEqual(client.post(path).status_code, 423)
                logout(auth, admin)
                self.assertEqual(client.get(path).status_code, 401)
            self.assertEqual(hashlib.sha256(data.read_bytes()).digest(), digest)


if __name__ == '__main__':
    unittest.main()
