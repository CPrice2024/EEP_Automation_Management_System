import hashlib
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import accept_invitation, create_invitation, initialize_test_flows, login
from local_auth.http_prototype import COOKIE
from local_auth.scoped_dispatch import (assign_case_scope, create_scope, create_scoped_dispatch_router,
                                        grant_scope, initialize_test_scopes, remove_case_scope, revoke_scope)


class ScopedDispatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.auth = Path(self.tmp.name) / 'auth.db'
        self.data = Path(self.tmp.name) / 'operational-fixture.db'
        initialize_test_store(self.auth)
        initialize_test_flows(self.auth)
        initialize_test_scopes(self.auth)
        bootstrap_admin(self.auth, 'admin', 'administrator password')
        self.admin = login(self.auth, 'admin', 'administrator password')
        self.user, invitation = create_invitation(self.auth, self.admin, 'support')
        accept_invitation(self.auth, invitation, 'support user password')
        self.support = login(self.auth, 'support', 'support user password')
        with closing(sqlite3.connect(self.data)) as db, db:
            db.execute('''CREATE TABLE sems_dispatch_cases (
                case_id TEXT PRIMARY KEY,submission_id TEXT,rule_code TEXT,title TEXT,
                category TEXT,priority TEXT,status TEXT,created_at TEXT,updated_at TEXT)''')
            db.executemany('INSERT INTO sems_dispatch_cases VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', [
                ('case-a','asset-a','QC-A','Case A','DESK_REVIEW','LOW','OPEN','2026-01-01','2026-01-01'),
                ('case-b','asset-b','QC-B','Case B','DESK_REVIEW','LOW','OPEN','2026-01-01','2026-01-01'),
                ('case-c','asset-c','QC-C','Case C','DESK_REVIEW','LOW','OPEN','2026-01-01','2026-01-01')])
        app = FastAPI()
        app.include_router(create_scoped_dispatch_router(self.auth, self.data))
        self.client = TestClient(app, base_url='https://test.local')
        self.addCleanup(self.client.close)

    def test_explicit_scope_is_required_and_cross_scope_is_denied(self):
        self.assertEqual(self.client.get('/api/secure-dispatch/cases').status_code, 401)
        self.client.cookies.set(COOKIE, self.support)
        self.assertEqual(self.client.get('/api/secure-dispatch/cases').status_code, 403)
        first = create_scope(self.auth, self.admin, 'TEAM', 'Team A')
        second = create_scope(self.auth, self.admin, 'REGION', 'Region B')
        with self.assertRaises(PermissionError):
            grant_scope(self.auth, self.support, self.user, second)
        with self.assertRaises(PermissionError):
            assign_case_scope(self.auth, self.data, self.support, 'does-not-exist', second)
        grant_scope(self.auth, self.admin, self.user, first)
        assign_case_scope(self.auth, self.data, self.admin, 'case-a', first)
        assign_case_scope(self.auth, self.data, self.admin, 'case-b', second)
        before = hashlib.sha256(self.data.read_bytes()).hexdigest()
        result = self.client.get('/api/secure-dispatch/cases', headers={'x-role':'ADMIN'})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()['total'], 1)
        self.assertEqual([row['case_id'] for row in result.json()['items']], ['case-a'])
        self.assertEqual(self.client.get('/api/secure-dispatch/cases?category=DESK_REVIEW').json()['total'], 1)
        self.assertEqual(self.client.get('/api/secure-dispatch/cases?category=FIELD_REVISIT').json()['total'], 0)
        self.assertEqual(self.client.get('/api/secure-dispatch/cases?category=INVALID').status_code, 422)
        self.assertEqual(result.headers['cache-control'], 'no-store')
        self.assertEqual(hashlib.sha256(self.data.read_bytes()).hexdigest(), before)
        remove_case_scope(self.auth, self.admin, 'case-a', first)
        self.assertEqual(self.client.get('/api/secure-dispatch/cases').json()['total'], 0)
        assign_case_scope(self.auth, self.data, self.admin, 'case-a', first)
        self.client.cookies.set(COOKIE, self.admin)
        self.assertEqual(self.client.get('/api/secure-dispatch/cases?limit=1').json()['total'], 3)
        self.client.cookies.set(COOKIE, self.support)
        revoke_scope(self.auth, self.admin, self.user, first)
        self.assertEqual(self.client.get('/api/secure-dispatch/cases').status_code, 403)
        with closing(sqlite3.connect(self.auth)) as db:
            events = db.execute('SELECT action,scope_id,subject_id FROM auth_scope_audit ORDER BY rowid').fetchall()
        self.assertIn(('SCOPE_GRANTED', first, self.user), events)
        self.assertIn(('SCOPE_REVOKED', first, self.user), events)
        self.assertIn(('CASE_SCOPE_ASSIGNED', first, 'case-a'), events)
        self.assertIn(('CASE_SCOPE_REMOVED', first, 'case-a'), events)


if __name__ == '__main__':
    unittest.main()
