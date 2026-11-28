import hashlib
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import initialize_test_flows
from local_auth.mvp_preview import create_preview
from local_auth.mvp_sample import create_sample
from local_auth.scoped_dispatch import initialize_test_scopes


class PreviewTests(unittest.TestCase):
    def test_sample_preview_does_not_lock_account_after_five_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            auth, data, static = root / 'auth.db', root / 'data.db', root / 'dist'
            static.mkdir()
            (static / 'index.html').write_text('Synthetic preview', encoding='utf-8')
            initialize_test_store(auth)
            initialize_test_flows(auth)
            initialize_test_scopes(auth)
            bootstrap_admin(auth, 'admin', 'administrator password')
            create_sample(data)
            app = create_preview(auth, data, static, 'https://127.0.0.1:8443',
                                 assignment_demo=True, sample_no_account_limit=True)
            origin = {'origin': 'https://127.0.0.1:8443'}
            with TestClient(app, base_url='https://127.0.0.1:8443') as client:
                for _ in range(6):
                    result = client.post('/auth/local/login', headers=origin,
                                         json={'username': 'admin', 'password': 'incorrect password'})
                    self.assertEqual(result.status_code, 401)
                result = client.post('/auth/local/login', headers=origin,
                                     json={'username': 'admin', 'password': 'administrator password'})
                self.assertEqual(result.status_code, 200)
                csrf = client.get('/auth/local/session').json()['csrf_token']
                changed = client.post('/auth/local/change-password', headers={**origin, 'x-csrf-token': csrf},
                                      json={'current_password': 'administrator password', 'new_password': 'replacement password'})
                self.assertEqual(changed.status_code, 200)

    def test_sample_is_new_and_readable_without_overwriting(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'sample.db'
            create_sample(path)
            digest = hashlib.sha256(path.read_bytes()).digest()
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM sems_dispatch_tasks').fetchone()[0], 1)
            with self.assertRaises(FileExistsError):
                create_sample(path)
            self.assertEqual(hashlib.sha256(path.read_bytes()).digest(), digest)

    def test_preview_serves_only_static_and_held_secure_api(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            auth, data, static = root / 'auth.db', root / 'data.db', root / 'dist'
            static.mkdir()
            (static / 'index.html').write_text('Synthetic preview', encoding='utf-8')
            initialize_test_store(auth)
            initialize_test_flows(auth)
            initialize_test_scopes(auth)
            bootstrap_admin(auth, 'admin', 'administrator password')
            create_sample(data)
            before = hashlib.sha256(data.read_bytes()).digest()
            app = create_preview(auth, data, static, 'https://127.0.0.1:8443')
            with TestClient(app, base_url='https://127.0.0.1:8443') as client:
                self.assertIn('Synthetic preview', client.get('/').text)
                self.assertEqual(client.get('/api/secure-dispatch/tasks').status_code, 401)
                self.assertEqual(client.get('/api/dispatch/cases').status_code, 423)
                self.assertEqual(client.post('/').status_code, 423)
                self.assertEqual(client.get('/docs').status_code, 423)
                self.assertEqual(client.get('/', headers={'host': 'attacker.example'}).status_code, 400)
                result = client.post('/auth/local/login', headers={'origin': 'https://127.0.0.1:8443'},
                                     json={'username':'admin', 'password':'administrator password'})
                self.assertEqual(result.status_code, 200)
                self.assertEqual(client.get('/auth/local/session').status_code, 200)
                self.assertEqual(client.get('/api/secure-dispatch/tasks').json()['total'], 1)
                self.assertEqual(client.get('/api/secure-dispatch/cases').json()['total'], 2)
                self.assertEqual(client.get('/api/secure-dispatch/surveyors').json()['total'], 1)
            with TestClient(app, base_url='http://127.0.0.1:8443') as client:
                self.assertEqual(client.get('/').status_code, 423)
                self.assertEqual(client.get('/auth/local/session').status_code, 400)
            self.assertEqual(hashlib.sha256(data.read_bytes()).digest(), before)
            with self.assertRaises(ValueError):
                create_preview(auth, auth, static, 'https://127.0.0.1:8443')
            with self.assertRaises(ValueError):
                create_preview(auth, root / 'missing.db', static, 'https://127.0.0.1:8443')


if __name__ == '__main__':
    unittest.main()
