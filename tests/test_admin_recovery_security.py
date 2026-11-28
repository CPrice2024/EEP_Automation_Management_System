import sqlite3
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import (accept_invitation, change_password, create_invitation,
                              initialize_test_flows, issue_admin_recovery, login,
                              redeem_admin_recovery)


class AdminRecoverySecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'isolated.db'
        initialize_test_store(self.path)
        initialize_test_flows(self.path)
        bootstrap_admin(self.path, 'admin', 'administrator password')
        self.session = login(self.path, 'admin', 'administrator password')

    def test_support_and_wrong_password_cannot_issue_admin_code(self):
        _, invitation = create_invitation(self.path, self.session, 'support')
        accept_invitation(self.path, invitation, 'support user password')
        support = login(self.path, 'support', 'support user password')
        with self.assertRaises(PermissionError):
            issue_admin_recovery(self.path, support, 'support user password')
        with self.assertRaises(ValueError):
            issue_admin_recovery(self.path, self.session, 'incorrect password')
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM auth_admin_recovery').fetchone()[0], 0)

    def test_replacement_expiry_and_password_change_invalidate_codes(self):
        old, _ = issue_admin_recovery(self.path, self.session, 'administrator password')
        replacement, _ = issue_admin_recovery(self.path, self.session, 'administrator password')
        with self.assertRaises(ValueError):
            redeem_admin_recovery(self.path, old, 'replacement administrator password')
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE auth_admin_recovery SET expires_at=0 WHERE used_at IS NULL')
        with self.assertRaises(ValueError):
            redeem_admin_recovery(self.path, replacement, 'replacement administrator password')
        active, _ = issue_admin_recovery(self.path, self.session, 'administrator password')
        change_password(self.path, self.session, 'administrator password', 'changed administrator password')
        with self.assertRaises(ValueError):
            redeem_admin_recovery(self.path, active, 'replacement administrator password')

    def test_recovery_code_can_be_consumed_only_once_concurrently(self):
        code, _ = issue_admin_recovery(self.path, self.session, 'administrator password')
        barrier = Barrier(2)
        def attempt():
            barrier.wait(timeout=10)
            try:
                redeem_admin_recovery(self.path, code, 'replacement administrator password')
                return 'accepted'
            except ValueError:
                return 'rejected'
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: attempt(), range(2)))
        self.assertCountEqual(results, ['accepted', 'rejected'])


if __name__ == '__main__':
    unittest.main()
