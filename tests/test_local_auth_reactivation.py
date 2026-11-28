import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import (accept_invitation, create_invitation, deactivate_support,
                              initialize_test_flows, login, logout, reissue_support_invitation)


class ReactivationTests(unittest.TestCase):
    def test_reissue_requires_admin_and_new_password(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'test.db'
            initialize_test_store(path)
            initialize_test_flows(path)
            admin_id = bootstrap_admin(path, 'admin', 'administrator password')
            admin = login(path, 'admin', 'administrator password')
            user_id, old = create_invitation(path, admin, 'support')
            newer = reissue_support_invitation(path, admin, user_id)
            with self.assertRaises(ValueError):
                accept_invitation(path, old, 'support user password')
            accept_invitation(path, newer, 'support user password')
            support = login(path, 'support', 'support user password')
            with self.assertRaises(PermissionError):
                reissue_support_invitation(path, support, user_id)
            deactivate_support(path, admin, user_id)
            with self.assertRaises(PermissionError):
                logout(path, support)
            renewed = reissue_support_invitation(path, admin, user_id)
            with self.assertRaises(ValueError):
                login(path, 'support', 'support user password')
            accept_invitation(path, renewed, 'replacement support password')
            self.assertTrue(login(path, 'support', 'replacement support password'))
            with closing(sqlite3.connect(path)) as db:
                events = db.execute("SELECT actor_id,target_id FROM auth_event_targets WHERE event_type='IT_SUPPORT_INVITATION_REISSUED'").fetchall()
            self.assertEqual(events, [(admin_id, user_id), (admin_id, user_id)])


if __name__ == '__main__':
    unittest.main()
