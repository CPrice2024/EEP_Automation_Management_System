import unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4

from survey123_atlas_sync import prepare_submission, read_token, sync_once
from survey123_readonly import Survey123ReadError

LAYER = 'https://services9.arcgis.com/example/arcgis/rest/services/test/FeatureServer/0'

class Survey123AtlasSyncTests(unittest.TestCase):
    def setUp(self):
        self.globalid = str(uuid4())
        self.item = {'source_globalid': self.globalid, 'source_object_id': 12, 'asset_code': 'SS-001',
                     'asset_type': 'substation', 'substation': 'Test station', 'voltage_kv': 132,
                     'latitude': 9.0, 'longitude': 38.7}

    def test_stable_identity_and_reference_data_not_overwritten(self):
        collection = MagicMock()
        reader = MagicMock()
        reader.page.return_value = {'total': 1, 'items': [self.item]}
        with patch('survey123_atlas_sync.read_token', return_value='test-token'), patch('survey123_atlas_sync.Survey123Reader', return_value=reader):
            self.assertEqual(sync_once(collection, LAYER, 'id', 'secret'), 1)
            self.assertEqual(sync_once(collection, LAYER, 'id', 'secret'), 1)
        first, second = collection.update_one.call_args_list
        self.assertEqual(first.args[0], second.args[0])
        self.assertEqual(first.args[0]['source_type'], 'SURVEY123')
        self.assertEqual(first.args[1]['$setOnInsert']['status'], 'REVIEW_REQUIRED')
        self.assertNotIn('status', first.args[1]['$set'])
        self.assertTrue(first.kwargs['upsert'])

    def test_missing_id_or_asset_code_rejected_before_page_is_written(self):
        reader = MagicMock()
        reader.page.return_value = {'total': 2, 'items': [self.item, {**self.item, 'source_globalid': ''}]}
        collection = MagicMock()
        with patch('survey123_atlas_sync.read_token', return_value='test-token'), patch('survey123_atlas_sync.Survey123Reader', return_value=reader), self.assertRaises(Survey123ReadError):
            sync_once(collection, LAYER, 'id', 'secret')
        collection.update_one.assert_not_called()
        with self.assertRaises(Survey123ReadError):
            prepare_submission(LAYER, {**self.item, 'asset_code': ''})

    def test_empty_source_never_changes_atlas(self):
        reader, collection = MagicMock(), MagicMock()
        reader.page.return_value = {'total': 0, 'items': []}
        with patch('survey123_atlas_sync.read_token', return_value='test-token'), patch('survey123_atlas_sync.Survey123Reader', return_value=reader):
            self.assertEqual(sync_once(collection, LAYER, 'id', 'secret'), 0)
        collection.update_one.assert_not_called()

    def test_token_error_does_not_expose_secret(self):
        http = MagicMock()
        http.post.return_value.status_code = 200
        http.post.return_value.json.return_value = {'error': {'message': 'private-secret'}}
        with self.assertRaises(Survey123ReadError) as error:
            read_token('id', 'private-secret', http=http)
        self.assertNotIn('private-secret', str(error.exception))
        self.assertFalse(http.post.call_args.kwargs['allow_redirects'])

if __name__ == '__main__':
    unittest.main()
