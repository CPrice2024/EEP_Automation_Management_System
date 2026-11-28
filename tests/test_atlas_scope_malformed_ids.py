"""Malformed mapping rows must never match missing MongoDB fields."""
import unittest
from unittest.mock import MagicMock

from atlas_mvp_assets import list_assets
from atlas_mvp_cases import list_cases, list_case_events
from atlas_mvp_reference_review import list_records
from atlas_mvp_relationships import list_relationships
from atlas_mvp_surveyors import list_surveyors
from atlas_mvp_tasks import list_tasks


class MalformedScopeIdTests(unittest.TestCase):
    def setUp(self):
        self.client, self.db = MagicMock(), MagicMock()
        self.session = self.client.start_session.return_value.__enter__.return_value
        self.session.with_transaction.side_effect = lambda callback: callback(self.session)
        self.db.auth_sessions.find_one.return_value = {'user_id': 'support', 'credential_version': 1}
        self.db.auth_users.find_one.return_value = {'_id': 'support', 'role': 'IT_SUPPORT'}
        self.db.auth_scope_grants.distinct.return_value = [None, '', '  ', 42, 'scope']
        self.db.auth_case_scopes.distinct.return_value = [None, '', 'case']
        self.db.auth_staff_scopes.distinct.return_value = [None, '', 'staff']
        self.db.cases.distinct.return_value = [None, '', 'asset']

    def test_all_readers_reject_invalid_scope_grants(self):
        self.db.auth_scope_grants.distinct.return_value = [None, '', '  ', 42]
        calls = [lambda: list_assets(self.client, self.db, 'token'),
                 lambda: list_cases(self.client, self.db, 'token'),
                 lambda: list_case_events(self.client, self.db, 'token', 'case'),
                 lambda: list_surveyors(self.client, self.db, 'token'),
                 lambda: list_tasks(self.client, self.db, 'token'),
                 lambda: list_relationships(self.client, self.db, 'token'),
                 lambda: list_records(self.client, self.db, 'token', kind='reference_qc')]
        for call in calls:
            with self.subTest(call=call), self.assertRaises(PermissionError):
                call()

    def test_invalid_subjects_do_not_enter_in_queries(self):
        list_cases(self.client, self.db, 'token')
        self.assertEqual(self.db.cases.count_documents.call_args.args[0], {'case_id': {'$in': ['case']}})
        list_surveyors(self.client, self.db, 'token')
        self.assertEqual(self.db.staff.count_documents.call_args.args[0], {'role': 'SURVEYOR', 'staff_id': {'$in': ['staff']}})
        list_assets(self.client, self.db, 'token')
        self.assertEqual(self.db.assets.count_documents.call_args.args[0], {'id': {'$in': ['asset']}})
        list_relationships(self.client, self.db, 'token')
        self.assertEqual(self.db.asset_relationships.count_documents.call_args.args[0], {'from_asset_guid': {'$in': ['asset']}, 'to_asset_guid': {'$in': ['asset']}})
        list_records(self.client, self.db, 'token', kind='reference_qc')
        self.assertEqual(self.db.reference_review.count_documents.call_args.args[0], {'kind': 'reference_qc', 'asset_id': {'$in': ['asset']}})
        list_tasks(self.client, self.db, 'token')
        self.assertEqual(self.db.tasks.count_documents.call_args.args[0], {'$and': [{'$or': [{'case_id': {'$in': ['case']}, 'surveyor_id': {'$in': ['staff']}}]}]})


if __name__ == '__main__':
    unittest.main()
