import unittest
from unittest.mock import MagicMock

from atlas_mvp_assets import list_assets, _reference_voltage, _link_survey_substations


class AtlasAssetAccessTests(unittest.TestCase):
    def setUp(self):
        self.client, self.db = MagicMock(), MagicMock()
        self.session = self.client.start_session.return_value.__enter__.return_value
        self.session.with_transaction.side_effect = lambda callback: callback(self.session)
        self.db.auth_sessions.find_one.return_value = {'user_id': 'support', 'credential_version': 1}
        self.db.auth_users.find_one.return_value = {'_id': 'support', 'role': 'IT_SUPPORT'}
        self.db.auth_scope_grants.distinct.return_value = ['team']
        self.db.auth_case_scopes.distinct.return_value = ['case']
        self.db.cases.distinct.return_value = ['asset']
        self.db.assets.count_documents.return_value = 1
        self.db.assets.find.return_value.sort.return_value.skip.return_value.limit.return_value = [{'id': 'asset'}]

    def test_support_only_sees_scoped_case_linked_assets(self):
        page = list_assets(self.client, self.db, 'token', status='PASSED')
        self.assertEqual(page['total'], 1)
        self.assertEqual(self.db.assets.count_documents.call_args.args[0],
                         {'id': {'$in': ['asset']}, 'status': 'PASSED'})

    def test_admin_sees_all_and_no_scope_denied(self):
        self.db.auth_users.find_one.return_value = {'_id': 'admin', 'role': 'ADMIN'}
        list_assets(self.client, self.db, 'token')
        self.assertEqual(self.db.assets.count_documents.call_args.args[0], {})
        self.db.auth_users.find_one.return_value = {'_id': 'support', 'role': 'IT_SUPPORT'}
        self.db.auth_scope_grants.distinct.return_value = []
        with self.assertRaises(PermissionError):
            list_assets(self.client, self.db, 'token')

    def test_type_filter_preserves_scope_and_rejects_invalid_types(self):
        list_assets(self.client, self.db, 'token', asset_type='substation')
        self.assertEqual(self.db.assets.count_documents.call_args.args[0],
                         {'id': {'$in': ['asset']}, 'asset_type': {'$regex': '^substation$', '$options': 'i'}})
        with self.assertRaises(ValueError):
            list_assets(self.client, self.db, 'token', asset_type='other')

    def test_missing_or_invalid_case_asset_ids_never_broaden_access(self):
        self.db.cases.distinct.return_value = [None, '', '   ', 123, 'asset']
        list_assets(self.client, self.db, 'token')
        self.assertEqual(self.db.assets.count_documents.call_args.args[0], {'id': {'$in': ['asset']}})
        self.db.cases.distinct.return_value = [None, '']
        list_assets(self.client, self.db, 'token')
        self.assertEqual(self.db.assets.count_documents.call_args.args[0], {'id': {'$in': []}})

    def test_reference_voltage_is_derived_without_exposing_source_data(self):
        documents = [
            {'id': 'reference', 'source_type': 'ADDIS_UNVERIFIED_REFERENCE', 'voltage_kv': None,
             'source_data': {'remarks': '132 kV; ratio 132/15; in service 1999'}},
            {'id': 'recorded', 'source_type': 'ADDIS_UNVERIFIED_REFERENCE', 'voltage_kv': 230,
             'source_data': {'remarks': '132 kV; ratio 132/15'}},
            {'id': 'submission', 'voltage_kv': None, 'source_data': {'remarks': '132 kV;'}}]
        self.db.assets.find.return_value.sort.return_value.skip.return_value.limit.return_value = documents
        items = list_assets(self.client, self.db, 'token')['items']
        self.assertEqual(items[0]['voltage_kv'], 132)
        self.assertEqual(items[0]['voltage_source'], 'reference_remarks')
        self.assertEqual(items[1]['voltage_kv'], 230)
        self.assertIsNone(items[2]['voltage_kv'])
        self.assertTrue(all('source_data' not in item for item in items))

    def test_voltage_extraction_rejects_ambiguous_or_unlabelled_values(self):
        for remarks in (None, '', 'ratio 132/15; in service 1999', '132/15 kV',
                        '132 kV; another 230 kV', '0 kV;', '-132 kV;'):
            with self.subTest(remarks=remarks):
                self.assertIsNone(_reference_voltage(remarks))
        self.assertEqual(_reference_voltage(' 230 kv; ratio 230/15'), 230)

    def test_matches_unique_reference_within_scope_without_modifying_records(self):
        items = [{'id': 'survey', 'source_type': 'SURVEY123', 'asset_type': 'substation', 'asset_code': ' ss-001 '}]
        self.db.assets.find.return_value = iter([{'id': 'ref', 'asset_code': 'SS-001', 'substation': 'Addis Center'}])
        _link_survey_substations(self.db, items, {'id': {'$in': ['ref', 'survey']}}, self.session)
        self.assertEqual(items[0]['reference_match']['id'], 'ref')
        self.assertEqual(self.db.assets.find.call_args.args[0]['id'], {'$in': ['ref', 'survey']})
        self.db.assets.update_one.assert_not_called()

    def test_missing_ambiguous_and_unrelated_codes_never_guess(self):
        items = [{'source_type': 'SURVEY123', 'asset_type': 'substation', 'asset_code': code} for code in ['SS-001', 'SS-002']]
        self.db.assets.find.return_value = iter([{'id': 'one', 'asset_code': 'SS-001'}, {'id': 'two', 'asset_code': 'SS-001'}])
        _link_survey_substations(self.db, items, {}, self.session)
        self.assertIsNone(items[0]['reference_match'])
        self.assertIsNone(items[1]['reference_match'])

    def test_non_substation_submission_is_not_matched(self):
        items = [{'source_type': 'SURVEY123', 'asset_type': 'tower', 'asset_code': 'SS-001'}]
        _link_survey_substations(self.db, items, {}, self.session)
        self.db.assets.find.assert_not_called()


if __name__ == '__main__':
    unittest.main()
