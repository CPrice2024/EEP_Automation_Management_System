import unittest
from unittest.mock import MagicMock

from survey123_readonly import Survey123ReadError, Survey123Reader


URL = 'https://services.arcgis.com/example/arcgis/rest/services/survey/FeatureServer/0'


def response(value, status=200):
    result = MagicMock(status_code=status)
    result.json.return_value = value
    return result


def metadata():
    return {'geometryType': 'esriGeometryPoint', 'capabilities': 'Query',
            'objectIdField': 'OBJECTID', 'fields': [{'name': 'OBJECTID'}, {'name': 'asset_code'}]}


class Survey123ReaderTests(unittest.TestCase):
    def setUp(self):
        self.http = MagicMock()
        self.reader = Survey123Reader(URL, 'private-test-token', http=self.http)

    def test_reads_mapped_points_in_wgs84_without_token_in_url(self):
        self.http.post.side_effect = [response(metadata()), response({'objectIds': [2, 1]}), response({
            'spatialReference': {'wkid': 4326}, 'features': [
                {'attributes': {'OBJECTID': 2, 'asset_code': 'B'}, 'geometry': None},
                {'attributes': {'OBJECTID': 1, 'asset_code': 'A'}, 'geometry': {'x': 38.75, 'y': 9.03}},
            ]})]
        result = self.reader.page({'asset_code': 'asset_code'})
        self.assertEqual(result['total'], 2)
        self.assertEqual((result['items'][0]['longitude'], result['items'][0]['latitude']), (38.75, 9.03))
        self.assertIsNone(result['items'][1]['latitude'])
        for call in self.http.post.call_args_list:
            self.assertNotIn('private-test-token', call.args[0])
            self.assertFalse(call.kwargs['allow_redirects'])
        self.assertEqual(self.http.post.call_args.kwargs['data']['outSR'], '4326')

    def test_rejects_untrusted_or_embedded_credentials(self):
        for url in (URL.replace('services.arcgis.com', 'arcgis.com.example.org'), URL + '?token=bad',
                    URL.replace('https://', 'http://')):
            with self.assertRaises(Survey123ReadError):
                Survey123Reader(url, 'token', http=self.http)

    def test_requires_query_access(self):
        self.http.post.return_value = response({**metadata(), 'capabilities': 'Create,Editing'})
        with self.assertRaises(Survey123ReadError):
            self.reader.metadata()

    def test_rejects_unknown_mapping_before_query(self):
        self.http.post.return_value = response(metadata())
        with self.assertRaises(Survey123ReadError):
            self.reader.page({'asset_code': 'unknown_field'})
        self.assertEqual(self.http.post.call_count, 1)

    def test_pagination_sorts_ids_before_selecting(self):
        self.http.post.side_effect = [response(metadata()), response({'objectIds': [4, 2, 3, 1]}), response({
            'spatialReference': {'wkid': 4326}, 'features': [
                {'attributes': {'OBJECTID': 3, 'asset_code': 'C'}, 'geometry': {'x': 38, 'y': 9}},
                {'attributes': {'OBJECTID': 2, 'asset_code': 'B'}, 'geometry': {'x': 38, 'y': 9}},
            ]})]
        result = self.reader.page({'asset_code': 'asset_code'}, offset=1, limit=2)
        self.assertEqual(result['total'], 4)
        self.assertEqual([item['source_object_id'] for item in result['items']], [2, 3])
        self.assertEqual(self.http.post.call_args.kwargs['data']['objectIds'], '2,3')

    def test_rejects_wrong_projection_and_incomplete_page(self):
        for result in ({'spatialReference': {'wkid': 3857}, 'features': []},
                       {'spatialReference': {'wkid': 4326}, 'features': []}):
            self.http.post.side_effect = [response(metadata()), response({'objectIds': [1]}), response(result)]
            with self.assertRaises(Survey123ReadError):
                self.reader.page({'asset_code': 'asset_code'})

    def test_never_returns_source_error_details(self):
        self.http.post.return_value = response({'error': {'message': 'private-test-token'}})
        with self.assertRaises(Survey123ReadError) as error:
            self.reader.metadata()
        self.assertNotIn('private-test-token', str(error.exception))


if __name__ == '__main__':
    unittest.main()
