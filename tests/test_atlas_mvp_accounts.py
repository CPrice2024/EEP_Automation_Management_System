import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from atlas_mvp_accounts import create_support_account


class AtlasAccountStorageTests(unittest.TestCase):
    def setUp(self):
        self.client, self.db = MagicMock(), MagicMock()
        self.session = self.client.start_session.return_value.__enter__.return_value
        self.session.with_transaction.side_effect = lambda callback: callback(self.session)

    def test_creates_hashed_password_and_audit_in_same_transaction(self):
        self.db.auth_sessions.find_one_and_update.return_value = {'user_id':'admin', 'credential_version':1}
        self.db.auth_users.find_one_and_update.return_value = {'_id': 'admin'}
        account = create_support_account(self.client, self.db, 'admin-token', ' Support@example.test ', 'synthetic password')
        stored = self.db.auth_users.insert_one.call_args.args[0]
        audit = self.db.auth_security_events.insert_one.call_args.args[0]
        self.assertEqual(stored['_id'], account)
        self.assertEqual(stored['username_key'], 'support@example.test')
        self.assertNotEqual(stored['password_hash'], 'synthetic password')
        self.assertEqual(audit['target_id'], account)
        self.assertEqual(audit['actor_id'], 'admin')
        self.assertIs(self.db.auth_users.insert_one.call_args.kwargs['session'], self.session)
        self.assertIs(self.db.auth_security_events.insert_one.call_args.kwargs['session'], self.session)

    def test_rejects_non_admin_without_writing(self):
        self.db.auth_sessions.find_one_and_update.return_value = {'user_id':'support', 'credential_version':1}
        self.db.auth_users.find_one_and_update.return_value = None
        with self.assertRaises(PermissionError):
            create_support_account(self.client, self.db, 'support', 'other@example.test', 'synthetic password')
        self.db.auth_users.insert_one.assert_not_called()
        self.db.auth_security_events.insert_one.assert_not_called()

    def test_rejects_missing_or_revoked_session_without_writing(self):
        self.db.auth_sessions.find_one_and_update.return_value = None
        with self.assertRaises(PermissionError):
            create_support_account(self.client, self.db, 'invalid-token', 'other@example.test', 'synthetic password')
        self.db.auth_users.find_one_and_update.assert_not_called()
        self.db.auth_users.insert_one.assert_not_called()

    def test_rejects_short_password_before_opening_session(self):
        with self.assertRaises(ValueError):
            create_support_account(self.client, self.db, 'admin', 'support@example.test', 'short')
        self.client.start_session.assert_not_called()

    def test_accepts_six_character_password(self):
        self.db.auth_sessions.find_one_and_update.return_value = {'user_id': 'admin', 'credential_version': 1}
        self.db.auth_users.find_one_and_update.return_value = {'_id': 'admin'}
        create_support_account(self.client, self.db, 'admin-token', 'support@example.test', 'abcdef')
        self.db.auth_users.insert_one.assert_called_once()
        self.assertNotEqual(self.db.auth_users.insert_one.call_args.args[0]['password_hash'], 'abcdef')


if __name__ == '__main__':
    unittest.main()
