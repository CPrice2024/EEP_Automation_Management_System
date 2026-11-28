import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from atlas_client import atlas_settings, open_atlas


class AtlasClientTests(unittest.TestCase):
    def test_reads_explicit_settings_and_uses_selected_database(self):
        env = {'EEP_ATLAS_URI': 'mongodb+srv://example.invalid/', 'EEP_ATLAS_DATABASE': 'eep_test'}
        factory = MagicMock()
        client, database = open_atlas(factory, env)
        self.assertIs(client, factory.return_value)
        self.assertIs(database, factory.return_value.__getitem__.return_value)
        factory.return_value.__getitem__.assert_called_once_with('eep_test')

    def test_missing_or_invalid_settings_fail_closed_without_secret_in_error(self):
        for env in ({}, {'EEP_ATLAS_URI': 'mongodb://secret@example.invalid', 'EEP_ATLAS_DATABASE': 'eep'},
                    {'EEP_ATLAS_URI': 'mongodb+srv://secret@example.invalid', 'EEP_ATLAS_DATABASE': 'bad/name'}):
            with self.assertRaises(ValueError) as error:
                atlas_settings(env)
            self.assertNotIn('secret', str(error.exception))

    def test_existing_mongodb_uri_is_supported_and_conflicts_rejected(self):
        env = {'MONGODB_URI': 'mongodb+srv://example.invalid/', 'EEP_ATLAS_DATABASE': 'eep_test'}
        self.assertEqual(atlas_settings(env), ('mongodb+srv://example.invalid/', 'eep_test'))
        env['EEP_ATLAS_URI'] = 'mongodb+srv://other.invalid/'
        with self.assertRaises(ValueError):
            atlas_settings(env)


if __name__ == '__main__':
    unittest.main()
