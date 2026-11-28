import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from atlas_mvp_surveyors import list_surveyors


class AtlasSurveyorAccessTests(unittest.TestCase):
    def setUp(self):
        self.client, self.db = MagicMock(), MagicMock()
        self.session = self.client.start_session.return_value.__enter__.return_value
        self.session.with_transaction.side_effect = lambda callback: callback(self.session)
        self.db.auth_sessions.find_one.return_value = {'user_id': 'support', 'credential_version': 1}
        self.db.auth_users.find_one.return_value = {'_id': 'support', 'role': 'IT_SUPPORT'}
        self.db.auth_scope_grants.distinct.return_value = ['team-a']
        self.db.auth_staff_scopes.distinct.return_value = ['staff-a']
        self.db.staff.count_documents.return_value = 1
        self.db.staff.find.return_value.sort.return_value.skip.return_value.limit.return_value = [{'staff_id': 'staff-a'}]

    def test_support_can_only_list_scoped_surveyors(self):
        result = list_surveyors(self.client, self.db, 'token')
        self.assertEqual(result['items'], [{'staff_id': 'staff-a'}])
        self.assertEqual(self.db.staff.count_documents.call_args.args[0],
                         {'role': 'SURVEYOR', 'staff_id': {'$in': ['staff-a']}})
        self.assertEqual(self.db.auth_staff_scopes.distinct.call_args.args[1], {'scope_id': {'$in': ['team-a']}})
        self.assertNotIn('password_hash', self.db.staff.find.call_args.args[1])

    def test_admin_lists_surveyors_without_scope_filter(self):
        self.db.auth_users.find_one.return_value = {'_id': 'admin', 'role': 'ADMIN'}
        list_surveyors(self.client, self.db, 'token')
        self.assertEqual(self.db.staff.count_documents.call_args.args[0], {'role': 'SURVEYOR'})
        self.db.auth_staff_scopes.distinct.assert_not_called()

    def test_unscoped_or_revoked_session_fails_closed(self):
        self.db.auth_scope_grants.distinct.return_value = []
        with self.assertRaises(PermissionError):
            list_surveyors(self.client, self.db, 'token')
        self.db.staff.find.assert_not_called()
        self.db.auth_sessions.find_one.return_value = None
        with self.assertRaises(PermissionError):
            list_surveyors(self.client, self.db, 'token')

    def test_invalid_page_is_rejected_before_database_access(self):
        with self.assertRaises(ValueError):
            list_surveyors(self.client, self.db, 'token', limit=101)
        self.client.start_session.assert_not_called()


if __name__ == '__main__':
    unittest.main()
