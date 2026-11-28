import unittest
from unittest.mock import MagicMock, patch

from atlas_mvp_admin_recovery import issue_recovery, redeem_recovery


class AtlasAdminRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.client, self.db = MagicMock(), MagicMock()
        self.session = self.client.start_session.return_value.__enter__.return_value
        self.session.with_transaction.side_effect = lambda callback: callback(self.session)
        self.db.auth_users.find_one.return_value = {'username': 'admin'}
        self.db.auth_users.find_one_and_update.return_value = {'_id': 'admin'}
        self.db.auth_sessions.find_one_and_update.return_value = {'user_id': 'admin', 'credential_version': 1}
        self.db.auth_admin_recovery.find_one_and_update.return_value = {'user_id': 'admin'}
        self.db.auth_users.update_one.return_value.modified_count = 1

    @patch('atlas_mvp_admin_recovery.logout')
    @patch('atlas_mvp_admin_recovery.login', return_value='verification')
    @patch('atlas_mvp_admin_recovery.principal', return_value=('admin', 'ADMIN'))
    def test_issuance_reauthenticates_and_hashes_code(self, _principal, _login, logout):
        code, _ = issue_recovery(self.client, self.db, 'original', 'synthetic password')
        self.assertNotEqual(code, self.db.auth_admin_recovery.insert_one.call_args.args[0]['_id'])
        logout.assert_called_once_with(self.db, 'verification')

    @patch('atlas_mvp_admin_recovery.principal', return_value=('support', 'IT_SUPPORT'))
    def test_support_cannot_issue_admin_recovery(self, _principal):
        with self.assertRaises(PermissionError):
            issue_recovery(self.client, self.db, 'token', 'synthetic password')
        self.db.auth_admin_recovery.insert_one.assert_not_called()

    @patch('atlas_mvp_admin_recovery._reserve_attempt', return_value=True)
    def test_redeem_revokes_sessions_and_is_single_use(self, _reserve):
        redeem_recovery(self.client, self.db, 'code', 'synthetic password')
        self.db.auth_sessions.update_many.assert_called_once()
        self.assertIsNone(self.db.auth_admin_recovery.find_one_and_update.call_args.args[0]['used_at'])
        self.db.auth_admin_recovery.find_one_and_update.return_value = None
        with self.assertRaises(ValueError):
            redeem_recovery(self.client, self.db, 'code', 'synthetic password')


if __name__ == '__main__':
    unittest.main()
