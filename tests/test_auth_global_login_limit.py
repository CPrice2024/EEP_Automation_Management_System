import sqlite3
import sys
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import initialize_test_flows, login


class GlobalLoginLimitTests(unittest.TestCase):
    def test_global_limit_rejects_before_hashing_and_expires(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'isolated.db'
            initialize_test_store(path)
            initialize_test_flows(path)
            bootstrap_admin(path, 'admin', 'administrator password')
            now = int(time.time())
            with closing(sqlite3.connect(path)) as db, db:
                db.executemany('INSERT INTO auth_login_attempts VALUES (?, ?, ?)',
                               [(str(i), f'other-{i}', now) for i in range(50)])
            with patch('local_auth.flows._password_hasher') as hasher:
                with self.assertRaises(ValueError):
                    login(path, 'admin', 'administrator password')
                hasher.verify.assert_not_called()
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('UPDATE auth_login_attempts SET attempted_at=?', (now - 61,))
            self.assertTrue(login(path, 'admin', 'administrator password'))


if __name__ == '__main__':
    unittest.main()
