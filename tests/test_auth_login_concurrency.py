import sqlite3
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Event
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import initialize_test_flows, login


class LoginConcurrencyTests(unittest.TestCase):
    def test_hashing_does_not_hold_write_lock_and_deactivation_blocks_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'isolated.db'
            initialize_test_store(path)
            initialize_test_flows(path)
            bootstrap_admin(path, 'admin', 'administrator password')
            started, proceed = Event(), Event()
            def verify(_hash, _password):
                started.set()
                if not proceed.wait(10):
                    raise RuntimeError('test timed out')
                return True
            with patch('local_auth.flows._password_hasher') as hasher:
                hasher.verify.side_effect = verify
                with ThreadPoolExecutor(max_workers=1) as pool:
                    future = pool.submit(login, path, 'admin', 'administrator password')
                    try:
                        self.assertTrue(started.wait(10))
                        with closing(sqlite3.connect(path, timeout=1)) as db, db:
                            db.execute("UPDATE auth_users SET active=0 WHERE username='admin'")
                    finally:
                        proceed.set()
                    with self.assertRaises(ValueError):
                        future.result(timeout=10)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM auth_sessions').fetchone()[0], 0)


if __name__ == '__main__':
    unittest.main()
