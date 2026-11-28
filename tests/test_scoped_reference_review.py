import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from atlas_mvp_reference_review import list_records
from atlas_preview_http import create_atlas_test_app
from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import accept_invitation, create_invitation, initialize_test_flows, login
from local_auth.http_prototype import COOKIE
from local_auth.mvp_sample import create_sample
from local_auth.scoped_dispatch import assign_case_scope, create_scope, create_scoped_dispatch_router, grant_scope, initialize_test_scopes, revoke_scope
from local_auth.staging_hold import StagingOperationalHold


class ReferenceReviewTests(unittest.TestCase):
    def test_sqlite_scope_and_read_only_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            auth, data = Path(directory) / 'auth.db', Path(directory) / 'data.db'
            initialize_test_store(auth); initialize_test_flows(auth); initialize_test_scopes(auth)
            bootstrap_admin(auth, 'admin', 'administrator sample password')
            admin = login(auth, 'admin', 'administrator sample password')
            user, invite = create_invitation(auth, admin, 'support')
            accept_invitation(auth, invite, 'support sample password')
            support = login(auth, 'support', 'support sample password')
            create_sample(data); scope = create_scope(auth, admin, 'TEAM', 'Sample team'); grant_scope(auth, admin, user, scope)
            app = FastAPI(); app.include_router(create_scoped_dispatch_router(auth, data)); app.add_middleware(StagingOperationalHold)
            with TestClient(app, base_url='https://test.local') as client:
                for kind in ('transmission_line', 'reference_qc', 'reconciliation'):
                    path = f'/api/secure-dispatch/reference-review/{kind}'
                    self.assertEqual(client.get(path).status_code, 401)
                    client.cookies.set(COOKIE, support)
                    self.assertEqual(client.get(path).json()['total'], 0)
                    self.assertEqual(client.post(path).status_code, 423)
                    client.cookies.clear()
                assign_case_scope(auth, data, admin, '11111111-1111-4111-8111-111111111111', scope)
                client.cookies.set(COOKIE, support)
                for kind in ('transmission_line', 'reference_qc', 'reconciliation'):
                    response = client.get(f'/api/secure-dispatch/reference-review/{kind}')
                    self.assertEqual(response.json()['total'], 1)
                    self.assertEqual(response.headers['cache-control'], 'no-store')
                    self.assertIn('unverified', response.json()['notice'])
                revoke_scope(auth, admin, user, scope)
                self.assertEqual(client.get('/api/secure-dispatch/reference-review/reconciliation').status_code, 403)

    def test_atlas_filters_by_accessible_asset_and_fails_closed(self):
        client, db = MagicMock(), MagicMock()
        session = client.start_session.return_value.__enter__.return_value
        session.with_transaction.side_effect = lambda callback: callback(session)
        db.auth_sessions.find_one.return_value = {'user_id': 'support', 'credential_version': 1}
        db.auth_users.find_one.return_value = {'_id': 'support', 'role': 'IT_SUPPORT'}
        db.auth_scope_grants.distinct.return_value = ['scope']
        db.auth_case_scopes.distinct.return_value = ['case']
        db.cases.distinct.return_value = ['asset', None, '']
        db.reference_review.count_documents.return_value = 0
        db.reference_review.find.return_value.sort.return_value.skip.return_value.limit.return_value = []
        list_records(client, db, 'token', kind='reconciliation')
        self.assertEqual(db.reference_review.count_documents.call_args.args[0], {'kind': 'reconciliation', 'asset_id': {'$in': ['asset']}})
        db.auth_scope_grants.distinct.return_value = []
        with self.assertRaises(PermissionError):
            list_records(client, db, 'token', kind='reference_qc')
        with self.assertRaises(ValueError):
            list_records(client, db, 'token', kind='invalid')

    @patch('atlas_preview_http.atlas_mvp_reference_review.list_records')
    def test_atlas_http_rejects_unauthenticated_writes_and_invalid_kinds(self, reader):
        with TestClient(create_atlas_test_app(MagicMock(), MagicMock(), origin='https://127.0.0.1:8443'),
                        base_url='https://127.0.0.1:8443') as client:
            path = '/api/secure-dispatch/reference-review/reconciliation'
            self.assertEqual(client.get(path).status_code, 401)
            client.cookies.set(COOKIE, 'synthetic-token')
            reader.return_value = {'total': 0, 'items': []}
            self.assertEqual(client.get(path).status_code, 200)
            self.assertEqual(reader.call_args.kwargs['kind'], 'reconciliation')
            reader.side_effect = PermissionError('No operating scope assigned')
            self.assertEqual(client.get(path).status_code, 403)
            self.assertEqual(client.get('/api/secure-dispatch/reference-review/invalid').status_code, 422)
            self.assertEqual(client.post(path).status_code, 405)


if __name__ == '__main__':
    unittest.main()
