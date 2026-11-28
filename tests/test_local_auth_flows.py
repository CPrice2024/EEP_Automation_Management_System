import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import accept_invitation, accept_support_reset, create_invitation, deactivate_support, initialize_test_flows, issue_support_reset, login, logout


class LocalAccountFlowsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'auth.db'
        initialize_test_store(self.path)
        initialize_test_flows(self.path)
        bootstrap_admin(self.path, 'admin', 'administrator password')
        self.admin = login(self.path, 'admin', 'administrator password')

    def test_invitation_is_single_use_and_support_cannot_invite(self):
        user_id, invitation = create_invitation(self.path, self.admin, 'support')
        accept_invitation(self.path, invitation, 'support user password')
        with self.assertRaises(ValueError):
            accept_invitation(self.path, invitation, 'support user password')
        support = login(self.path, 'support', 'support user password')
        with self.assertRaises(PermissionError):
            create_invitation(self.path, support, 'escalation')
        with closing(sqlite3.connect(self.path)) as db:
            stored = db.execute('SELECT token_hash, user_id FROM auth_invitations').fetchone()
        self.assertNotEqual(stored[0], invitation)
        self.assertEqual(stored[1], user_id)

    def test_logout_and_bad_password_are_rejected(self):
        with self.assertRaises(ValueError):
            login(self.path, 'admin', 'wrong password')
        logout(self.path, self.admin)
        with self.assertRaises(PermissionError):
            create_invitation(self.path, self.admin, 'support')

    def test_expired_invitation_and_inactive_session_are_rejected(self):
        _, invitation = create_invitation(self.path, self.admin, 'support')
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE auth_invitations SET expires_at=0')
            db.execute("UPDATE auth_users SET active=0 WHERE username='admin'")
        with self.assertRaises(ValueError):
            accept_invitation(self.path, invitation, 'support user password')
        with self.assertRaises(PermissionError):
            create_invitation(self.path, self.admin, 'other')

    def test_failed_logins_are_limited_across_calls(self):
        for _ in range(5):
            with self.assertRaises(ValueError):
                login(self.path, 'admin', 'wrong password')
        with self.assertRaises(ValueError):
            login(self.path, 'admin', 'administrator password')
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM auth_login_attempts').fetchone()[0], 5)

    def test_deactivation_revokes_support_sessions(self):
        user_id, invitation = create_invitation(self.path, self.admin, 'support')
        accept_invitation(self.path, invitation, 'support user password')
        support = login(self.path, 'support', 'support user password')
        with self.assertRaises(PermissionError):
            deactivate_support(self.path, support, user_id)
        deactivate_support(self.path, self.admin, user_id)
        with self.assertRaises(PermissionError):
            logout(self.path, support)
        with self.assertRaises(ValueError):
            login(self.path, 'support', 'support user password')

    def test_admin_reset_revokes_sessions_and_is_single_use(self):
        user_id, invitation = create_invitation(self.path, self.admin, 'support')
        accept_invitation(self.path, invitation, 'support user password')
        support = login(self.path, 'support', 'support user password')
        with self.assertRaises(PermissionError):
            issue_support_reset(self.path, support, user_id)
        reset = issue_support_reset(self.path, self.admin, user_id)
        with self.assertRaises(PermissionError):
            logout(self.path, support)
        with self.assertRaises(ValueError):
            login(self.path, 'support', 'support user password')
        accept_support_reset(self.path, reset, 'replacement support password')
        with self.assertRaises(ValueError):
            accept_support_reset(self.path, reset, 'replacement support password')
        self.assertTrue(login(self.path, 'support', 'replacement support password'))
        with closing(sqlite3.connect(self.path)) as db:
            events = db.execute("SELECT target_id, event_type FROM auth_event_targets WHERE event_type LIKE 'PASSWORD_RESET_%'").fetchall()
        self.assertEqual(events, [(user_id, 'PASSWORD_RESET_ISSUED'), (user_id, 'PASSWORD_RESET_COMPLETED')])


if __name__ == '__main__':
    unittest.main()
