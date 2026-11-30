import unittest
import io
from contextlib import redirect_stdout
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from atlas_preview_http import create_atlas_hosted_app, create_atlas_test_app
from render_mvp import create_service, main


class HostedMVPTests(unittest.TestCase):
    def setUp(self):
        self.origin = 'https://example.vercel.app'
        self.host = 'eep-example.onrender.com'
        self.secret = 'a' * 64
        self.app = create_atlas_hosted_app(MagicMock(), MagicMock(), origin=self.origin,
                                           service_host=self.host, proxy_secret=self.secret)
        self.client = TestClient(self.app, base_url=f'https://{self.host}', headers={'x-eep-proxy-secret': self.secret})
        self.addCleanup(self.client.close)

    @patch('atlas_preview_http.atlas_mvp_sessions.login', return_value='test-session')
    def test_hosted_login_requires_origin_and_retains_account_limit(self, login):
        data = {'username': 'sample', 'password': 'synthetic-password'}
        self.assertEqual(self.client.post('/auth/local/login', json=data).status_code, 403)
        self.assertEqual(self.client.post('/auth/local/login', headers={'origin': 'https://evil.vercel.app'}, json=data).status_code, 403)
        response = self.client.post('/auth/local/login', headers={'origin': self.origin}, json=data)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(login.call_args.kwargs['sample_no_account_limit'])
        self.assertIn('secure', response.headers['set-cookie'].lower())
        self.assertIn('httponly', response.headers['set-cookie'].lower())

    def test_host_scheme_and_session_are_enforced(self):
        self.assertEqual(self.client.get('/api/secure-dispatch/assets').status_code, 401)
        self.assertEqual(self.client.get('/auth/local/session', headers={'host': 'wrong.onrender.com'}).status_code, 400)
        with TestClient(self.app, base_url=f'http://{self.host}') as direct:
            self.assertEqual(direct.get('/auth/local/session').status_code, 403)
            self.assertEqual(direct.get('/auth/local/session', headers={'x-eep-proxy-secret': 'b' * 64}).status_code, 403)
        self.assertEqual(self.client.post('/api/preview/surveyors').status_code, 404)

    def test_hosted_validation_and_local_restriction(self):
        for origin in ('http://example.vercel.app', 'https://example.vercel.app/path',
                       'https://attacker.com', 'https://example.vercel.app:443'):
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                create_atlas_hosted_app(None, None, origin=origin, service_host=self.host, proxy_secret=self.secret)
        with self.assertRaises(ValueError):
            create_atlas_hosted_app(None, None, origin=self.origin, service_host='*.onrender.com', proxy_secret=self.secret)
        with self.assertRaises(ValueError):
            create_atlas_hosted_app(None, None, origin=self.origin, service_host=self.host, proxy_secret='short')
        with self.assertRaises(ValueError):
            create_atlas_test_app(None, None, origin=self.origin)

    @patch('render_mvp.open_atlas')
    def test_service_rejects_missing_configuration_before_database_access(self, connect):
        with self.assertRaises(ValueError):
            create_service({'EEP_ATLAS_DATABASE': 'eep_sems_mvp_test', 'EEP_ATLAS_NAMESPACE': 'pitchdemo',
                            'EEP_FRONTEND_ORIGIN': self.origin, 'RENDER_EXTERNAL_HOSTNAME': self.host})
        connect.assert_not_called()

    def test_startup_reports_missing_setting_without_values(self):
        with patch.dict('os.environ', {'EEP_ATLAS_DATABASE': 'private-secret'}, clear=True), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(), 1)
        self.assertIn('EEP_ATLAS_DATABASE', output.getvalue())
        self.assertNotIn('private-secret', output.getvalue())

    @patch('render_mvp.create_service', side_effect=RuntimeError('mongodb+srv://sensitive-data'))
    def test_unexpected_startup_errors_do_not_expose_secrets(self, _service):
        with patch.dict('os.environ', {}, clear=True), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(), 1)
        self.assertNotIn('sensitive-data', output.getvalue())
        self.assertIn('database availability', output.getvalue())

    @patch('survey123_atlas_sync.start_sync_worker')
    @patch('render_mvp.open_atlas')
    def test_survey_sync_starts_only_when_enabled(self, connect, worker):
        client, database = MagicMock(), MagicMock()
        connect.return_value = (client, database)
        database.__getitem__.return_value.find_one.return_value = {'state': 'ready'}
        settings = {'EEP_ATLAS_DATABASE': 'eep_sems_mvp_test', 'EEP_ATLAS_NAMESPACE': 'pitchdemo',
                    'EEP_FRONTEND_ORIGIN': self.origin, 'RENDER_EXTERNAL_HOSTNAME': self.host,
                    'EEP_PROXY_SECRET': self.secret}
        app = create_service(settings)
        with TestClient(app, base_url=f'https://{self.host}'):
            worker.assert_not_called()
        worker.return_value = (MagicMock(), MagicMock())
        app = create_service({**settings, 'EEP_SURVEY123_SYNC_ENABLED': '1'})
        with TestClient(app, base_url=f'https://{self.host}'):
            worker.assert_called_once()
        worker.return_value[0].set.assert_called_once()

    @patch('render_mvp.open_atlas')
    def test_service_uses_existing_namespace_without_initializing_it(self, connect):
        client, database = MagicMock(), MagicMock()
        connect.return_value = (client, database)
        database.__getitem__.return_value.find_one.return_value = {'state': 'ready'}
        settings = {'EEP_ATLAS_DATABASE': 'eep_sems_mvp_test', 'EEP_ATLAS_NAMESPACE': 'pitchdemo',
                    'EEP_FRONTEND_ORIGIN': self.origin, 'RENDER_EXTERNAL_HOSTNAME': self.host,
                    'EEP_PROXY_SECRET': self.secret}
        app = create_service(settings)
        metadata = database['mvp_preview_pitchdemo_metadata']
        metadata.find_one.assert_called_once_with({'_id': 'bootstrap', 'state': 'ready'})
        metadata.insert_one.assert_not_called()
        metadata.update_one.assert_not_called()
        self.assertTrue(any(route.path == '/auth/local/login' for route in app.routes))


if __name__ == '__main__':
    unittest.main()
