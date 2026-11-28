import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from argon2 import PasswordHasher

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.bootstrap import bootstrap_admin, initialize_test_store


class BootstrapTests(unittest.TestCase):
    def test_bootstrap_stores_hash_and_audits_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'isolated.db'
            initialize_test_store(path)
            user_id = bootstrap_admin(path, 'first-admin', 'a long unique password')
            with closing(sqlite3.connect(path)) as db:
                row = db.execute('SELECT id, password_hash, role FROM auth_users').fetchone()
                events = db.execute('SELECT actor_id, event_type FROM auth_security_events').fetchall()
            self.assertEqual((row[0], row[2]), (user_id, 'ADMIN'))
            self.assertNotIn('a long unique password', row[1])
            self.assertTrue(PasswordHasher().verify(row[1], 'a long unique password'))
            self.assertEqual(events, [(user_id, 'ADMIN_BOOTSTRAPPED')])
            with self.assertRaises(ValueError):
                bootstrap_admin(path, 'other-admin', 'another unique password')

    def test_short_password_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'isolated.db'
            initialize_test_store(path)
            with self.assertRaises(ValueError):
                bootstrap_admin(path, 'admin', 'short')


if __name__ == '__main__':
    unittest.main()
