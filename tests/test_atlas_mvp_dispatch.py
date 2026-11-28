import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

from atlas_mvp_dispatch import assign_case, record_progress, register_surveyor


class AtlasSampleDispatchTests(unittest.TestCase):
    def setUp(self):
        self.client, self.db = MagicMock(), MagicMock()
        self.session = self.client.start_session.return_value.__enter__.return_value
        self.session.with_transaction.side_effect = lambda callback: callback(self.session)
        self.db.auth_sessions.find_one_and_update.return_value = {'user_id': 'support', 'credential_version': 1}
        self.db.auth_users.find_one_and_update.return_value = {'_id': 'support', 'role': 'IT_SUPPORT'}
        self.db.auth_scope_grants.distinct.return_value = ['team']
        self.db.auth_scope_grants.find_one_and_update.return_value = {'scope_id': 'team'}
        self.db.auth_case_scopes.find_one_and_update.return_value = {'case_id': 'case'}
        self.db.auth_staff_scopes.find_one_and_update.return_value = {'staff_id': 'staff'}
        self.db.staff.find_one_and_update.return_value = {'staff_id': 'staff'}
        self.db.tasks.find_one.return_value = None
        self.db.cases.find_one_and_update.return_value = {'case_id': 'case'}

    def test_cross_scope_assignment_is_denied(self):
        self.db.auth_staff_scopes.find_one_and_update.return_value = None
        with self.assertRaises(PermissionError):
            assign_case(self.client, self.db, 'token', 'case', 'staff', datetime.now(timezone.utc) + timedelta(days=1))
        self.db.tasks.insert_one.assert_not_called()

    def test_missing_scope_id_cannot_authorize_assignment(self):
        self.db.auth_scope_grants.distinct.return_value = [None, '', '  ']
        with self.assertRaises(PermissionError):
            assign_case(self.client, self.db, 'token', 'case', 'staff', datetime.now(timezone.utc) + timedelta(days=1))
        self.db.auth_case_scopes.find_one_and_update.assert_not_called()
        self.db.tasks.insert_one.assert_not_called()

    def test_valid_assignment_records_authenticated_actor(self):
        task_id = assign_case(self.client, self.db, 'token', 'case', 'staff', datetime.now(timezone.utc) + timedelta(days=1))
        self.assertEqual(self.db.tasks.insert_one.call_args.args[0]['task_id'], task_id)
        self.assertEqual(self.db.case_events.insert_one.call_args.args[0]['actor'], 'support')

    def test_registration_rejects_unassigned_scope(self):
        self.db.auth_scope_grants.find_one_and_update.return_value = None
        with self.assertRaises(PermissionError):
            register_surveyor(self.client, self.db, 'token', 'Synthetic', '+251911234567', 'other')
        self.db.staff.insert_one.assert_not_called()

    def test_submit_requires_evidence(self):
        with self.assertRaises(ValueError):
            record_progress(self.client, self.db, 'token', 'task', 'SUBMIT', '', '')
        self.client.start_session.assert_not_called()


if __name__ == '__main__':
    unittest.main()
