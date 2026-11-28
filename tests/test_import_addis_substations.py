import json
import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock

from tools.import_addis_substations import import_records, prepare_records


def sample_rows():
    return [dict(source_row=i, substation_guid=f'SS-{i:03}', substation_name=f'Station {i}',
                 latitude=9.0, longitude=38.0, import_status='UNVERIFIED', eep_region='test',
                 source_json=json.dumps({'source': i})) for i in range(31)]


class ReferenceImportTests(unittest.TestCase):
    def setUp(self):
        self.rows = sample_rows()
        self.records = prepare_records(self.rows, 'a' * 64, datetime.now(timezone.utc))
        self.client, self.collection = MagicMock(), MagicMock()
        self.session = self.client.start_session.return_value.__enter__.return_value
        self.session.with_transaction.side_effect = lambda operation: operation(self.session)

    def test_preserves_source_and_has_no_assignment(self):
        self.assertEqual(len(self.records), 31)
        self.assertEqual(self.records[0]['source_data'], {'source': 0})
        self.assertEqual(self.records[0]['status'], 'UNVERIFIED')
        self.assertNotIn('scope_id', self.records[0])

    def test_rejects_duplicate_id_and_invalid_coordinates(self):
        self.rows[1]['substation_guid'] = self.rows[0]['substation_guid']
        with self.assertRaises(ValueError):
            prepare_records(self.rows, 'a' * 64, datetime.now(timezone.utc))
        self.rows = sample_rows()
        self.rows[0]['latitude'] = 999
        with self.assertRaises(ValueError):
            prepare_records(self.rows, 'a' * 64, datetime.now(timezone.utc))

    def test_insert_and_idempotent_retry(self):
        self.collection.find.return_value = []
        self.assertEqual(import_records(self.client, self.collection, self.records), (31, 0))
        self.collection.insert_many.assert_called_once()
        self.collection.reset_mock()
        self.collection.find.return_value = self.records
        self.assertEqual(import_records(self.client, self.collection, self.records), (0, 31))
        self.collection.insert_many.assert_not_called()

    def test_conflict_never_inserts(self):
        self.collection.find.return_value = [{**self.records[0], 'substation': 'Changed'}]
        with self.assertRaises(ValueError):
            import_records(self.client, self.collection, self.records)
        self.collection.insert_many.assert_not_called()


if __name__ == '__main__':
    unittest.main()
