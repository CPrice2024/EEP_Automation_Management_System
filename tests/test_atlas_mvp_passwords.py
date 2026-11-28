import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from atlas_mvp_accounts import change_password, admin_reset_support_password


class AtlasPasswordTests(unittest.TestCase):
    def setUp(self):
        self.client, self.db = MagicMock(), MagicMock()
        self.session = self.client.start_session.return_value.__enter__.return_value
        self.session.with_transaction.side_effect = lambda callback: callback(self.session)
        self.db.auth_users.find_one.return_value = {'username':'support@example.test'}
        self.db.auth_sessions.find_one_and_update.return_value = {'user_id':'support', 'credential_version':1}
        self.db.auth_users.update_one.return_value.modified_count = 1

    @patch('atlas_mvp_accounts.logout')
    @patch('atlas_mvp_accounts.login', return_value='verification-token')
    @patch('atlas_mvp_accounts.principal', return_value=('support','IT_SUPPORT'))
    def test_password_change_revokes_sessions_and_records_actor(self, _principal, _login, logout):
        change_password(self.client, self.db, 'original-token', 'old synthetic password', 'new synthetic password')
        self.assertEqual(self.db.auth_users.update_one.call_args.args[1]['$inc'], {'credential_version':1})
        self.assertNotEqual(self.db.auth_users.update_one.call_args.args[1]['$set']['password_hash'], 'new synthetic password')
        self.db.auth_sessions.update_many.assert_called_once()
        self.assertEqual(self.db.auth_security_events.insert_one.call_args.args[0]['actor_id'], 'support')
        logout.assert_called_once_with(self.db, 'verification-token')

    @patch('atlas_mvp_accounts.logout')
    @patch('atlas_mvp_accounts.login', return_value='verification-token')
    @patch('atlas_mvp_accounts.principal', return_value=('support','IT_SUPPORT'))
    def test_rejects_changed_or_revoked_session(self, _principal, _login, logout):
        self.db.auth_sessions.find_one_and_update.side_effect = [None, {'user_id':'support', 'credential_version':1}]
        with self.assertRaises(PermissionError):
            change_password(self.client, self.db, 'original-token', 'old synthetic password', 'new synthetic password')
        self.db.auth_users.update_one.assert_not_called()
        logout.assert_called_once()

    def test_admin_reset_revokes_credentials_and_audits(self):
        self.db.auth_users.find_one_and_update.return_value = {'_id': 'admin'}
        admin_reset_support_password(self.client, self.db, 'admin-token', 'support', 'new synthetic password')
        query, update = self.db.auth_users.update_one.call_args.args
        self.assertEqual(query, {'_id': 'support', 'role': 'IT_SUPPORT', 'active': True})
        self.assertEqual(update['$inc'], {'credential_version': 1})
        self.assertNotEqual(update['$set']['password_hash'], 'new synthetic password')
        self.db.auth_sessions.update_many.assert_called_once()
        self.db.auth_password_resets.update_many.assert_called_once()
        self.db.auth_invitations.update_many.assert_called_once()
        self.assertEqual(self.db.auth_security_events.insert_one.call_args.args[0]['actor_id'], 'admin')

    def test_admin_reset_rejects_non_admin(self):
        self.db.auth_users.find_one_and_update.return_value = None
        with self.assertRaises(PermissionError):
            admin_reset_support_password(self.client, self.db, 'support-token', 'support', 'new synthetic password')
        self.db.auth_users.update_one.assert_not_called()


if __name__ == '__main__':
    unittest.main()
