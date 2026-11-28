import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from atlas_mvp_cases import list_cases, list_case_events


class AtlasCaseAccessTests(unittest.TestCase):
    def setUp(self):
        self.client, self.db = MagicMock(), MagicMock()
        self.session = self.client.start_session.return_value.__enter__.return_value
        self.session.with_transaction.side_effect = lambda callback: callback(self.session)
        self.db.auth_sessions.find_one.return_value = {'user_id':'support', 'credential_version':1}
        self.db.auth_users.find_one.return_value = {'_id':'support', 'role':'IT_SUPPORT'}
        self.db.auth_scope_grants.distinct.return_value = ['team-a']
        self.db.auth_case_scopes.distinct.return_value = ['case-a']
        self.db.cases.count_documents.return_value = 1
        self.db.cases.find.return_value.sort.return_value.skip.return_value.limit.return_value = [{'case_id':'case-a'}]

    def test_scoped_query_uses_only_granted_case_ids(self):
        result = list_cases(self.client, self.db, 'test-token')
        self.assertEqual(result['items'], [{'case_id':'case-a'}])
        self.assertEqual(self.db.cases.count_documents.call_args.args[0], {'case_id': {'$in':['case-a']}})
        self.assertEqual(self.db.auth_scope_grants.distinct.call_args.args[1], {'user_id':'support'})

    def test_no_scope_or_invalid_session_fails_closed(self):
        self.db.auth_scope_grants.distinct.return_value = []
        with self.assertRaises(PermissionError): list_cases(self.client, self.db, 'test-token')
        self.db.cases.find.assert_not_called()
        self.db.auth_sessions.find_one.return_value = None
        with self.assertRaises(PermissionError): list_cases(self.client, self.db, 'invalid-token')

    def test_invalid_page_rejected_without_access(self):
        with self.assertRaises(ValueError): list_cases(self.client, self.db, 'test-token', limit=101)
        self.client.start_session.assert_not_called()

    def test_case_history_denies_out_of_scope_case(self):
        self.db.auth_case_scopes.find_one.return_value = None
        with self.assertRaises(ValueError):
            list_case_events(self.client, self.db, 'test-token', 'other-case')
        self.db.case_events.find.assert_not_called()

    def test_case_history_reads_only_requested_case(self):
        self.db.auth_case_scopes.find_one.return_value = {'case_id': 'case-a'}
        self.db.cases.find_one.return_value = {'case_id': 'case-a'}
        self.db.case_events.find.return_value.sort.return_value.skip.return_value.limit.return_value = []
        list_case_events(self.client, self.db, 'test-token', 'case-a')
        self.assertEqual(self.db.case_events.find.call_args.args[0], {'case_id': 'case-a'})


if __name__ == '__main__':
    unittest.main()
