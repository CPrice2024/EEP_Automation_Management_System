import unittest
from unittest.mock import MagicMock

from atlas_mvp_scope_admin import change_mapping, create_scope, list_admin_records, list_scope_audit


class AtlasScopeAdminTests(unittest.TestCase):
    def setUp(self):
        self.client, self.db = MagicMock(), MagicMock()
        self.session = self.client.start_session.return_value.__enter__.return_value
        self.session.with_transaction.side_effect = lambda callback: callback(self.session)
        self.db.auth_sessions.find_one_and_update.return_value = {'user_id': 'admin', 'credential_version': 1}
        self.db.auth_users.find_one_and_update.return_value = {'_id': 'admin'}
        self.db.auth_scopes.find_one_and_update.return_value = {'_id': 'scope'}

    def test_support_role_cannot_create_scope(self):
        self.db.auth_users.find_one_and_update.return_value = None
        with self.assertRaises(PermissionError):
            create_scope(self.client, self.db, 'token', 'TEAM', 'Example')
        self.db.auth_scopes.insert_one.assert_not_called()

    def test_mapping_checks_target_and_audits_actor(self):
        change_mapping(self.client, self.db, 'token', 'scope', 'grants', 'support')
        query = self.db.auth_users.find_one_and_update.call_args_list[-1].args[0]
        self.assertEqual(query, {'_id': 'support', 'role': 'IT_SUPPORT', 'active': True})
        self.assertEqual(self.db.auth_scope_grants.insert_one.call_args.args[0],
                         {'user_id': 'support', 'scope_id': 'scope'})
        event = self.db.auth_security_events.insert_one.call_args.args[0]
        self.assertEqual((event['actor_id'], event['target_id']), ('admin', 'support'))

    def test_account_listing_excludes_password_fields(self):
        self.db.auth_users.find.return_value.sort.return_value.skip.return_value.limit.return_value = []
        list_admin_records(self.client, self.db, 'token', 'accounts')
        self.assertEqual(self.db.auth_users.find.call_args.args[1], {'username': 1, 'role': 1, 'active': 1})

    def test_missing_scope_fails_without_grant(self):
        self.db.auth_scopes.find_one_and_update.return_value = None
        with self.assertRaises(ValueError):
            change_mapping(self.client, self.db, 'token', 'missing', 'grants', 'support')
        self.db.auth_scope_grants.insert_one.assert_not_called()

    def test_scope_audit_requires_admin(self):
        self.db.auth_users.find_one_and_update.return_value = None
        with self.assertRaises(PermissionError):
            list_scope_audit(self.client, self.db, 'token')
        self.db.auth_security_events.find.assert_not_called()


if __name__ == '__main__':
    unittest.main()
