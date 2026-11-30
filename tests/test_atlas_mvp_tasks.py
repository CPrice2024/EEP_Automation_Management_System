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

    def test_only_resolves_details_referenced_by_authorized_tasks(self):
        self.db.tasks.count_documents.return_value = 1
        self.db.tasks.find.return_value.sort.return_value.skip.return_value.limit.return_value = [
            {'task_id': 'task-one', 'case_id': 'case-one', 'surveyor_id': 'staff-one'}]
        self.db.cases.find.return_value = [{'case_id': 'case-one', 'title': 'Inspect', 'submission_id': 'asset-one'}]
        self.db.staff.find.return_value = [{'staff_id': 'staff-one', 'display_name': 'Surveyor'}]
        self.db.assets.find.return_value = [{'id': 'asset-one', 'asset_code': 'SS-001', 'substation': 'Station'}]
        item = list_tasks(self.client, self.db, 'token')['items'][0]
        self.assertEqual((item['case_title'], item['surveyor_name'], item['asset_code']), ('Inspect', 'Surveyor', 'SS-001'))
        self.assertEqual(self.db.cases.find.call_args.args[0], {'case_id': {'$in': ['case-one']}})
        self.assertEqual(self.db.staff.find.call_args.args[0], {'staff_id': {'$in': ['staff-one']}})
        self.assertEqual(self.db.assets.find.call_args.args[0], {'id': {'$in': ['asset-one']}})

    def test_missing_related_records_leave_safe_empty_details(self):
        self.db.tasks.find.return_value.sort.return_value.skip.return_value.limit.return_value = [
            {'task_id': 'task-one', 'case_id': 'case-one', 'surveyor_id': 'staff-one'}]
        self.db.cases.find.return_value = []
        self.db.staff.find.return_value = []
        item = list_tasks(self.client, self.db, 'token')['items'][0]
        self.assertIsNone(item['case_title'])
        self.assertIsNone(item['asset_code'])
        self.db.assets.find.assert_not_called()


if __name__ == '__main__':
    unittest.main()
