import unittest
from unittest.mock import MagicMock

from atlas_mvp_tasks import list_tasks


class AtlasTaskAccessTests(unittest.TestCase):
    def setUp(self):
        self.client, self.db = MagicMock(), MagicMock()
        self.session = self.client.start_session.return_value.__enter__.return_value
        self.session.with_transaction.side_effect = lambda callback: callback(self.session)
        self.db.auth_sessions.find_one.return_value = {'user_id': 'support', 'credential_version': 1}
        self.db.auth_users.find_one.return_value = {'_id': 'support', 'role': 'IT_SUPPORT'}
        self.db.auth_scope_grants.distinct.return_value = ['one', 'two']
        self.db.auth_case_scopes.distinct.side_effect = [['case-one'], ['case-two']]
        self.db.auth_staff_scopes.distinct.side_effect = [['staff-one'], ['staff-two']]
        self.db.tasks.count_documents.return_value = 0
        self.db.tasks.find.return_value.sort.return_value.skip.return_value.limit.return_value = []

    def test_same_scope_must_cover_case_and_surveyor(self):
        list_tasks(self.client, self.db, 'token')
        pairs = self.db.tasks.count_documents.call_args.args[0]['$and'][0]['$or']
        self.assertEqual(pairs, [
            {'case_id': {'$in': ['case-one']}, 'surveyor_id': {'$in': ['staff-one']}},
            {'case_id': {'$in': ['case-two']}, 'surveyor_id': {'$in': ['staff-two']}},
        ])

    def test_missing_scope_and_revoked_session_rejected(self):
        self.db.auth_scope_grants.distinct.return_value = []
        with self.assertRaises(PermissionError):
            list_tasks(self.client, self.db, 'token')
        self.db.auth_sessions.find_one.return_value = None
        with self.assertRaises(PermissionError):
            list_tasks(self.client, self.db, 'token')
        self.db.tasks.find.assert_not_called()

    def test_invalid_status_is_rejected(self):
        with self.assertRaises(ValueError):
            list_tasks(self.client, self.db, 'token', status='invalid')
        self.client.start_session.assert_not_called()


if __name__ == '__main__':
    unittest.main()
