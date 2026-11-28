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
from local_auth.flows import accept_invitation, accept_support_reset, create_invitation, initialize_test_flows, issue_support_reset, login, logout


class AuthSecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'test.db'
        initialize_test_store(self.path)
        initialize_test_flows(self.path)
        self.admin_id = bootstrap_admin(self.path, 'admin', 'administrator password')
        self.admin_session = login(self.path, 'admin', 'administrator password')

    def race(self, operation):
        start = Barrier(2)
        def attempt():
            start.wait(timeout=10)
            try:
                operation()
                return 'accepted'
            except ValueError:
                return 'rejected'
        with ThreadPoolExecutor(max_workers=2) as pool:
            return list(pool.map(lambda _: attempt(), range(2)))

    def test_invitation_and_reset_each_accept_only_one_concurrent_use(self):
        user_id, invitation = create_invitation(self.path, self.admin_session, 'support')
        results = self.race(lambda: accept_invitation(self.path, invitation, 'support user password'))
        self.assertCountEqual(results, ['accepted', 'rejected'])
        reset = issue_support_reset(self.path, self.admin_session, user_id)
        results = self.race(lambda: accept_support_reset(self.path, reset, 'replacement password'))
        self.assertCountEqual(results, ['accepted', 'rejected'])
        with closing(sqlite3.connect(self.path)) as db:
            completed = db.execute("SELECT actor_id,target_id FROM auth_event_targets WHERE event_type='PASSWORD_RESET_COMPLETED'").fetchall()
        self.assertEqual(completed, [('RESET_TOKEN', user_id)])

    def test_expired_session_cannot_authorize(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE auth_sessions SET expires_at=0')
        with self.assertRaises(PermissionError):
            create_invitation(self.path, self.admin_session, 'support')
        with self.assertRaises(PermissionError):
            logout(self.path, self.admin_session)

    def test_reset_audit_has_actor_and_target_without_tokens(self):
        user_id, invitation = create_invitation(self.path, self.admin_session, 'support')
        accept_invitation(self.path, invitation, 'support user password')
        reset = issue_support_reset(self.path, self.admin_session, user_id)
        accept_support_reset(self.path, reset, 'replacement password')
        with closing(sqlite3.connect(self.path)) as db:
            events = db.execute("SELECT actor_id,target_id,event_type FROM auth_event_targets WHERE event_type LIKE 'PASSWORD_RESET_%'").fetchall()
        self.assertEqual(events, [(self.admin_id, user_id, 'PASSWORD_RESET_ISSUED'),
                                  ('RESET_TOKEN', user_id, 'PASSWORD_RESET_COMPLETED')])
        for secret in (self.admin_session, invitation, reset, 'replacement password'):
            self.assertNotIn(secret, str(events))


if __name__ == '__main__':
    unittest.main()
