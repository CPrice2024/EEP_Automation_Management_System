import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import relationship_registry as registry


class RegistryConnectionTests(unittest.TestCase):
    def test_transaction_commits_and_connection_closes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'test.db'
            with patch.object(registry, 'DB', path):
                with registry.conn() as db:
                    db.execute('CREATE TABLE example (value TEXT)')
                    db.execute('INSERT INTO example VALUES (?)', ('saved',))
                with self.assertRaises(sqlite3.ProgrammingError):
                    db.execute('SELECT 1')
                with registry.conn() as check:
                    self.assertEqual(check.execute('SELECT value FROM example').fetchone()[0], 'saved')

    def test_transaction_rolls_back_and_connection_closes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'test.db'
            with patch.object(registry, 'DB', path):
                with registry.conn() as db:
                    db.execute('CREATE TABLE example (value TEXT)')
                with self.assertRaisesRegex(RuntimeError, 'abort'):
                    with registry.conn() as db:
                        db.execute('INSERT INTO example VALUES (?)', ('not saved',))
                        raise RuntimeError('abort')
                with self.assertRaises(sqlite3.ProgrammingError):
                    db.execute('SELECT 1')
                with registry.conn() as check:
                    self.assertEqual(check.execute('SELECT COUNT(*) FROM example').fetchone()[0], 0)


if __name__ == '__main__':
    unittest.main()
