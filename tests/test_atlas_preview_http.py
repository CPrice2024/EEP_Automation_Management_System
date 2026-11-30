import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from pymongo.errors import ServerSelectionTimeoutError

from atlas_preview_http import create_atlas_test_app


class AtlasPreviewHTTPTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_atlas_test_app(MagicMock(), MagicMock(),
                                                       origin='https://127.0.0.1:8443'),
                                 base_url='https://127.0.0.1:8443')
        self.addCleanup(self.client.close)
        self.origin = {'origin': 'https://127.0.0.1:8443'}

    @patch('atlas_preview_http.atlas_mvp_sessions.logout', return_value=True)
    @patch('atlas_preview_http.atlas_mvp_sessions.principal', return_value=('synthetic', 'IT_SUPPORT'))
    @patch('atlas_preview_http.atlas_mvp_sessions.login', return_value='synthetic-token')
    def test_login_session_origin_and_csrf(self, login, principal, logout):
        payload = {'username': 'synthetic', 'password': 'synthetic password'}
        self.assertEqual(self.client.post('/auth/local/login', json=payload).status_code, 403)
        response = self.client.post('/auth/local/login', headers=self.origin, json=payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['cache-control'], 'no-store')
        self.assertIn('httponly', response.headers['set-cookie'].lower())
        session = self.client.get('/auth/local/session').json()
        self.assertEqual(session['role'], 'IT_SUPPORT')
        self.assertEqual(self.client.post('/auth/local/logout', headers=self.origin).status_code, 403)
        headers = {**self.origin, 'x-csrf-token': session['csrf_token']}
        self.assertEqual(self.client.post('/auth/local/logout', headers=headers).status_code, 200)
        login.assert_called_once()
        principal.assert_called_once()
        logout.assert_called_once()

    @patch('atlas_preview_http.atlas_mvp_cases.list_cases')
    def test_scoped_reads_and_denied_scope(self, reader):
        self.assertEqual(self.client.get('/api/secure-dispatch/cases').status_code, 401)
        self.client.cookies.set('__Host-eep_session', 'synthetic-token')
        reader.return_value = {'items': [{'case_id': 'sample'}], 'total': 1, 'limit': 1, 'offset': 0}
        self.assertEqual(self.client.get('/api/secure-dispatch/cases?limit=1').json()['total'], 1)
        self.assertEqual(reader.call_args.kwargs, {'limit': 1, 'offset': 0})
        reader.side_effect = PermissionError('No operating scope assigned')
        self.assertEqual(self.client.get('/api/secure-dispatch/cases').status_code, 403)
        reader.side_effect = PermissionError('Authentication required')
        self.assertEqual(self.client.get('/api/secure-dispatch/cases').status_code, 401)
        reader.side_effect = ServerSelectionTimeoutError('hidden driver details')
        response = self.client.get('/api/secure-dispatch/cases')
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('hidden driver details', response.text)

    @patch('atlas_preview_http.atlas_mvp_assets.list_assets')
    def test_substation_filter_is_forwarded_and_invalid_type_rejected(self, reader):
        self.client.cookies.set('__Host-eep_session', 'synthetic-token')
        reader.return_value = {'items': [], 'total': 0, 'limit': 20, 'offset': 20}
        response = self.client.get('/api/secure-dispatch/assets?asset_type=substation&limit=20&offset=20')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(reader.call_args.kwargs, {'limit': 20, 'offset': 20, 'status': None, 'asset_type': 'substation'})
        self.assertEqual(self.client.get('/api/secure-dispatch/assets?asset_type=invalid').status_code, 422)

    def test_unknown_and_insecure_routes_do_not_enable_writes(self):
        self.assertEqual(self.client.post('/api/secure-dispatch/cases').status_code, 405)
        with TestClient(create_atlas_test_app(MagicMock(), MagicMock(), origin='https://127.0.0.1:8443'),
                        base_url='http://127.0.0.1:8443') as client:
            self.assertEqual(client.get('/auth/local/session').status_code, 400)
        with self.assertRaises(ValueError):
            create_atlas_test_app(MagicMock(), MagicMock(), origin='https://example.test')
        create_atlas_test_app(MagicMock(), MagicMock(), origin='https://127.0.0.1:9443')
        with self.assertRaises(ValueError):
            create_atlas_test_app(MagicMock(), MagicMock(), origin='https://127.0.0.1:9443/path')

    @patch('atlas_preview_http.atlas_mvp_survey_reconciliation.link_submission', return_value='relationship')
    def test_survey_reconciliation_write_requires_csrf_and_admin(self, link):
        from local_auth.http_prototype import csrf_for_session
        payload = {'submission_id': 'submission', 'reference_id': 'reference'}
        self.assertEqual(self.client.post('/api/secure-dispatch/survey-reconciliation', json=payload).status_code, 403)
        self.client.cookies.set('__Host-eep_session', 'synthetic-token')
        self.assertEqual(self.client.post('/api/secure-dispatch/survey-reconciliation', headers=self.origin, json=payload).status_code, 403)
        headers = {**self.origin, 'x-csrf-token': csrf_for_session('synthetic-token')}
        link.side_effect = PermissionError('Administrator access required')
        self.assertEqual(self.client.post('/api/secure-dispatch/survey-reconciliation', headers=headers, json=payload).status_code, 403)
        link.side_effect = None
        self.assertEqual(self.client.post('/api/secure-dispatch/survey-reconciliation', headers=headers, json=payload).json(), {'relationship_id': 'relationship'})

    @patch('atlas_preview_http.atlas_mvp_scope_admin.create_scope', return_value='scope-id')
    @patch('atlas_preview_http.atlas_mvp_accounts.create_support_account', return_value='support-id')
    def test_administration_writes_require_origin_csrf_and_admin(self, create_account, create_scope):
        from local_auth.http_prototype import csrf_for_session
        self.client.cookies.set('__Host-eep_session', 'synthetic-token')
        payload = {'username': 'support@example.test', 'password': 'synthetic password'}
        self.assertEqual(self.client.post('/auth/local/test-accounts', json=payload).status_code, 403)
        self.assertEqual(self.client.post('/auth/local/test-accounts', headers=self.origin, json=payload).status_code, 403)
        headers = {**self.origin, 'x-csrf-token': csrf_for_session('synthetic-token')}
        create_account.side_effect = PermissionError('Administrator access required')
        self.assertEqual(self.client.post('/auth/local/test-accounts', headers=headers, json=payload).status_code, 403)
        create_account.side_effect = None
        result = self.client.post('/auth/local/test-accounts', headers=headers, json=payload)
        self.assertEqual(result.status_code, 201)
        self.assertNotIn(payload['password'], result.text)
        scope = self.client.post('/api/secure-dispatch/scopes', headers=headers,
                                 json={'kind': 'TEAM', 'label': 'Sample team'})
        self.assertEqual(scope.status_code, 201)
        create_scope.assert_called_once()

    @patch('atlas_preview_http.atlas_mvp_invitations.accept_invitation')
    @patch('atlas_preview_http.atlas_mvp_invitations.create_invitation', return_value=('user-id', 'invite-code'))
    def test_invitation_requires_admin_csrf_and_activation_origin(self, invite, activate):
        from local_auth.http_prototype import csrf_for_session
        self.client.cookies.set('__Host-eep_session', 'synthetic-token')
        body = {'username': 'support@example.test'}
        self.assertEqual(self.client.post('/auth/local/invitations', headers=self.origin, json=body).status_code, 403)
        headers = {**self.origin, 'x-csrf-token': csrf_for_session('synthetic-token')}
        invite.side_effect = PermissionError('Administrator access required')
        self.assertEqual(self.client.post('/auth/local/invitations', headers=headers, json=body).status_code, 403)
        invite.side_effect = None
        response = self.client.post('/auth/local/invitations', headers=headers, json=body)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.headers['cache-control'], 'no-store')
        activation = {'token': 'invite-code', 'password': 'synthetic password'}
        self.assertEqual(self.client.post('/auth/local/activate', json=activation).status_code, 403)
        self.assertEqual(self.client.post('/auth/local/activate', headers=self.origin, json=activation).status_code, 200)
        activate.side_effect = ValueError('Invalid invitation')
        self.assertEqual(self.client.post('/auth/local/activate', headers=self.origin, json=activation).status_code, 400)


if __name__ == '__main__':
    unittest.main()
