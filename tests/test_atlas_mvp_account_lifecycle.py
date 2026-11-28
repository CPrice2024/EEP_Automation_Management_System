import unittest
from unittest.mock import MagicMock, patch

from atlas_mvp_account_lifecycle import accept_reset, manage_support


class AccountLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.client, self.db = MagicMock(), MagicMock()
        self.session = self.client.start_session.return_value.__enter__.return_value
        self.session.with_transaction.side_effect = lambda callback: callback(self.session)
        self.db.auth_sessions.find_one_and_update.return_value = {'user_id': 'admin', 'credential_version': 1}
        self.db.auth_users.find_one_and_update.return_value = {'_id': 'admin'}
        self.db.auth_scope_grants.find.return_value = [{'scope_id': 'team'}]
        self.db.auth_password_resets.find_one_and_update.return_value = {'user_id': 'support'}
        self.db.auth_users.update_one.return_value.modified_count = 1

    def test_deactivate_revokes_sessions_grants_and_audits(self):
        manage_support(self.client, self.db, 'token', 'support', 'deactivate')
        self.db.auth_sessions.update_many.assert_called_once()
        self.db.auth_scope_grants.delete_many.assert_called_once()
        events = [call.args[0]['event_type'] for call in self.db.auth_security_events.insert_one.call_args_list]
        self.assertIn('SCOPE_REVOKED_ON_DEACTIVATION', events)
        self.assertIn('IT_SUPPORT_DEACTIVATED', events)

    def test_non_admin_cannot_reset(self):
        self.db.auth_users.find_one_and_update.return_value = None
        with self.assertRaises(PermissionError):
            manage_support(self.client, self.db, 'token', 'support', 'reset')
        self.db.auth_password_resets.insert_one.assert_not_called()

    def test_reset_token_is_hashed_and_old_sessions_revoked(self):
        token = manage_support(self.client, self.db, 'admin', 'support', 'reset')
        self.assertNotEqual(token, self.db.auth_password_resets.insert_one.call_args.args[0]['_id'])
        self.db.auth_sessions.update_many.assert_called_once()

    @patch('atlas_mvp_account_lifecycle._reserve_attempt', return_value=True)
    def test_redeem_is_single_use_and_hashes_password(self, _reserve):
        accept_reset(self.client, self.db, 'reset-token', 'synthetic password')
        self.assertIsNone(self.db.auth_password_resets.find_one_and_update.call_args.args[0]['used_at'])
        self.assertNotEqual(self.db.auth_users.update_one.call_args.args[1]['$set']['password_hash'], 'synthetic password')
        self.db.auth_password_resets.find_one_and_update.return_value = None
        with self.assertRaises(ValueError):
            accept_reset(self.client, self.db, 'reset-token', 'synthetic password')


if __name__ == '__main__':
    unittest.main()
