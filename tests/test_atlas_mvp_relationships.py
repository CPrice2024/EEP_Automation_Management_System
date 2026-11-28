import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from atlas_mvp_relationships import list_relationships


class RelationshipAccessTests(unittest.TestCase):
    def setUp(self):
        self.client, self.db = MagicMock(), MagicMock()
        self.session = self.client.start_session.return_value.__enter__.return_value
        self.session.with_transaction.side_effect = lambda callback: callback(self.session)
        self.db.auth_sessions.find_one.return_value = {'user_id': 'support', 'credential_version': 1}
        self.db.auth_users.find_one.return_value = {'_id': 'support', 'role': 'IT_SUPPORT'}
        self.db.auth_scope_grants.distinct.return_value = ['team']
        self.db.auth_case_scopes.distinct.return_value = ['case']
        self.db.cases.distinct.return_value = ['asset-a', 'asset-b', None]
        self.db.asset_relationships.count_documents.return_value = 1
        self.db.asset_relationships.find.return_value.sort.return_value.skip.return_value.limit.return_value = [
            {'relationship_guid': 'link', 'verification_status': 'DRAFT'}]

    def test_both_sides_must_be_within_scope(self):
        result = list_relationships(self.client, self.db, 'token')
        self.assertEqual(result['total'], 1)
        self.assertEqual(self.db.asset_relationships.count_documents.call_args.args[0], {
            'from_asset_guid': {'$in': ['asset-a', 'asset-b']},
            'to_asset_guid': {'$in': ['asset-a', 'asset-b']}})
        self.assertIn('unverified', result['notice'])

    def test_admin_can_read_and_missing_scope_cannot(self):
        self.db.auth_users.find_one.return_value = {'_id': 'admin', 'role': 'ADMIN'}
        list_relationships(self.client, self.db, 'token')
        self.assertEqual(self.db.asset_relationships.count_documents.call_args.args[0], {})
        self.db.auth_users.find_one.return_value = {'_id': 'support', 'role': 'IT_SUPPORT'}
        self.db.auth_scope_grants.distinct.return_value = []
        with self.assertRaises(PermissionError):
            list_relationships(self.client, self.db, 'token')

    def test_invalid_session_and_page_fail_before_read(self):
        self.db.auth_sessions.find_one.return_value = None
        with self.assertRaises(PermissionError):
            list_relationships(self.client, self.db, 'token')
        with self.assertRaises(ValueError):
            list_relationships(self.client, self.db, 'token', limit=101)
        self.db.asset_relationships.find.assert_not_called()


if __name__ == '__main__':
    unittest.main()
