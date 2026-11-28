import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from atlas_mvp_sessions import principal, logout


class AtlasSessionTests(unittest.TestCase):
    def setUp(self):
        self.db = MagicMock()

    def test_expired_or_missing_session_is_rejected(self):
        self.db.auth_sessions.find_one.return_value = None
        self.assertIsNone(principal(self.db, 'synthetic token'))
        self.assertIn('$gt', self.db.auth_sessions.find_one.call_args.args[0]['expires_at'])
        self.db.auth_users.find_one.assert_not_called()

    def test_changed_credentials_or_inactive_user_invalidates_session(self):
        self.db.auth_sessions.find_one.return_value = {'user_id': 'user', 'credential_version': 7}
        self.db.auth_users.find_one.return_value = None
        self.assertIsNone(principal(self.db, 'synthetic token'))
        user_filter = self.db.auth_users.find_one.call_args.args[0]
        self.assertTrue(user_filter['active'])
        self.assertEqual(user_filter['credential_version'], 7)

    def test_logout_is_single_use(self):
        self.db.auth_sessions.update_one.return_value.modified_count = 1
        self.assertTrue(logout(self.db, 'synthetic token'))
        self.db.auth_sessions.update_one.return_value.modified_count = 0
        self.assertFalse(logout(self.db, 'synthetic token'))
        self.assertFalse(logout(self.db, ''))


if __name__ == '__main__':
    unittest.main()
