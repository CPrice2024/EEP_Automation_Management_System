import unittest
from unittest.mock import MagicMock, patch

from atlas_mvp_survey_reconciliation import link_submission


class SurveyReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.client, self.db = MagicMock(), MagicMock()
        self.session = self.client.start_session.return_value.__enter__.return_value
        self.session.with_transaction.side_effect = lambda fn: fn(self.session)
        self.db.assets.find_one.side_effect = [{'id': 'survey'}, {'id': 'reference'}]
        self.db.asset_relationships.find_one.return_value = None

    @patch('atlas_mvp_survey_reconciliation._admin', return_value=('verified-admin', 'now'))
    def test_saves_unverified_link_with_verified_actor_and_audit(self, _admin):
        rid = link_submission(self.client, self.db, 'token', 'survey', 'reference')
        update = self.db.asset_relationships.update_one.call_args.args[1]
        self.assertEqual(update['$set']['verification_status'], 'UNVERIFIED')
        self.assertEqual(update['$set']['reviewed_by'], 'verified-admin')
        self.assertEqual(update['$set']['to_asset_guid'], 'reference')
        self.assertEqual(self.db.auth_security_events.insert_one.call_args.args[0]['actor_id'], 'verified-admin')
        self.assertEqual(self.db.asset_relationships.update_one.call_args.args[0], {'_id': rid})
        self.db.assets.update_one.assert_not_called()

    @patch('atlas_mvp_survey_reconciliation._admin', side_effect=PermissionError('denied'))
    def test_denied_user_cannot_read_or_write_records(self, _admin):
        with self.assertRaises(PermissionError):
            link_submission(self.client, self.db, 'token', 'survey', 'reference')
        self.db.assets.find_one.assert_not_called()
        self.db.asset_relationships.update_one.assert_not_called()

    @patch('atlas_mvp_survey_reconciliation._admin', return_value=('admin', 'now'))
    def test_missing_reference_cannot_be_linked(self, _admin):
        self.db.assets.find_one.side_effect = [{'id': 'survey'}, None]
        with self.assertRaises(ValueError):
            link_submission(self.client, self.db, 'token', 'survey', 'reference')
        self.db.asset_relationships.update_one.assert_not_called()
        self.db.auth_security_events.insert_one.assert_not_called()

    @patch('atlas_mvp_survey_reconciliation._admin', return_value=('admin', 'now'))
    def test_repeated_identical_link_does_not_create_duplicate_audit(self, _admin):
        self.db.asset_relationships.find_one.return_value = {'relationship_type': 'SURVEY_REFERENCE',
            'from_asset_guid': 'survey', 'to_asset_guid': 'reference'}
        link_submission(self.client, self.db, 'token', 'survey', 'reference')
        self.db.asset_relationships.update_one.assert_not_called()
        self.db.auth_security_events.insert_one.assert_not_called()

    @patch('atlas_mvp_survey_reconciliation._admin', return_value=('admin', 'now'))
    def test_changing_a_link_records_the_previous_reference(self, _admin):
        self.db.asset_relationships.find_one.return_value = {'relationship_type': 'SURVEY_REFERENCE',
            'from_asset_guid': 'survey', 'to_asset_guid': 'old-reference'}
        link_submission(self.client, self.db, 'token', 'survey', 'reference')
        event = self.db.auth_security_events.insert_one.call_args.args[0]
        self.assertEqual(event['previous_reference_id'], 'old-reference')
        self.assertEqual(event['reference_id'], 'reference')


if __name__ == '__main__':
    unittest.main()
