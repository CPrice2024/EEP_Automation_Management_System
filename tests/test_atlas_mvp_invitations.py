import unittest
from unittest.mock import MagicMock, patch

from atlas_mvp_invitations import accept_invitation, create_invitation


class AtlasInvitationTests(unittest.TestCase):
    def setUp(self):
        self.client, self.db = MagicMock(), MagicMock()
        self.session = self.client.start_session.return_value.__enter__.return_value
        self.session.with_transaction.side_effect = lambda callback: callback(self.session)
        self.db.auth_sessions.find_one_and_update.return_value = {'user_id': 'admin', 'credential_version': 1}
        self.db.auth_users.find_one_and_update.return_value = {'_id': 'admin'}
        self.db.auth_invitations.find_one_and_update.return_value = {'user_id': 'support'}
        self.db.auth_users.update_one.return_value.modified_count = 1

    def test_invitation_records_hashed_token_and_pending_user(self):
        user_id, token = create_invitation(self.client, self.db, 'session', 'support@example.test')
        account = self.db.auth_users.insert_one.call_args.args[0]
        invitation = self.db.auth_invitations.insert_one.call_args.args[0]
        self.assertFalse(account['active'])
        self.assertEqual(invitation['user_id'], user_id)
        self.assertNotEqual(invitation['_id'], token)
        self.assertEqual(self.db.auth_security_events.insert_one.call_args.args[0]['actor_id'], 'admin')

    def test_non_admin_cannot_invite(self):
        self.db.auth_users.find_one_and_update.return_value = None
        with self.assertRaises(PermissionError):
            create_invitation(self.client, self.db, 'session', 'support@example.test')
        self.db.auth_users.insert_one.assert_not_called()

    @patch('atlas_mvp_invitations._reserve_attempt', return_value=True)
    def test_activation_requires_unexpired_unused_token(self, _reserve):
        accept_invitation(self.client, self.db, 'invitation', 'synthetic password')
        query = self.db.auth_invitations.find_one_and_update.call_args.args[0]
        self.assertIsNone(query['used_at'])
        self.assertIn('$gt', query['expires_at'])
        update = self.db.auth_users.update_one.call_args.args[1]
        self.assertTrue(update['$set']['active'])
        self.assertNotEqual(update['$set']['password_hash'], 'synthetic password')

    @patch('atlas_mvp_invitations._reserve_attempt', return_value=True)
    def test_invalid_or_used_invitation_is_rejected(self, _reserve):
        self.db.auth_invitations.find_one_and_update.return_value = None
        with self.assertRaises(ValueError):
            accept_invitation(self.client, self.db, 'invitation', 'synthetic password')
        self.db.auth_users.update_one.assert_not_called()

    @patch('atlas_mvp_invitations._reserve_attempt', return_value=False)
    def test_activation_throttle_fails_before_transaction(self, _reserve):
        with self.assertRaises(ValueError):
            accept_invitation(self.client, self.db, 'invitation', 'synthetic password')
        self.client.start_session.assert_not_called()


if __name__ == '__main__':
    unittest.main()
