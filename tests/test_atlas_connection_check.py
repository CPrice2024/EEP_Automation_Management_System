import importlib.util
import unittest
from pathlib import Path
from unittest.mock import MagicMock


spec = importlib.util.spec_from_file_location('atlas_check', Path(__file__).resolve().parents[1] / 'tools' / 'check_atlas_connection.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class AtlasConnectionCheckTests(unittest.TestCase):
    def test_ping_and_close(self):
        factory = MagicMock()
        module.check('mongodb+srv://example.invalid/', factory)
        factory.return_value.admin.command.assert_called_once_with('ping')
        factory.return_value.close.assert_called_once()

    def test_failure_closes_client(self):
        factory = MagicMock()
        factory.return_value.admin.command.side_effect = RuntimeError('sample failure')
        with self.assertRaises(RuntimeError):
            module.check('mongodb+srv://example.invalid/', factory)
        factory.return_value.close.assert_called_once()

    def test_other_protocol_rejected_without_connecting(self):
        factory = MagicMock()
        with self.assertRaises(ValueError):
            module.check('mongodb://example.invalid/', factory)
        factory.assert_not_called()


if __name__ == '__main__':
    unittest.main()
