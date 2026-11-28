import importlib.util
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path


spec = importlib.util.spec_from_file_location(
    'sqlite_atlas_inventory', Path(__file__).resolve().parents[1] / 'tools' / 'sqlite_atlas_inventory.py')
inventory = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inventory)


class SchemaInventoryTests(unittest.TestCase):
    def test_reports_schema_relationships_without_record_or_default_values(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / 'sample db.sqlite'
            with closing(sqlite3.connect(source)) as db, db:
                db.executescript('''
                    CREATE TABLE parent (id INTEGER PRIMARY KEY, name TEXT DEFAULT 'private-default');
                    CREATE TABLE child (id INTEGER PRIMARY KEY, parent_id INTEGER NOT NULL,
                        FOREIGN KEY(parent_id) REFERENCES parent(id));
                    CREATE UNIQUE INDEX child_parent ON child(parent_id);
                    INSERT INTO parent (name) VALUES ('private-record');
                ''')
            before = source.read_bytes()
            report = inventory.inspect_schema(source)
            self.assertEqual(before, source.read_bytes())
            self.assertNotIn('private-record', str(report))
            self.assertNotIn('private-default', str(report))
            child = next(item for item in report['tables'] if item['table'] == 'child')
            self.assertEqual(child['foreign_keys'][0]['target_table'], 'parent')
            self.assertEqual(child['indexes'][0]['columns'], ['parent_id'])
            self.assertTrue(child['indexes'][0]['unique'])

    def test_missing_database_is_not_created(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / 'missing.sqlite'
            with self.assertRaises(FileNotFoundError):
                inventory.inspect_schema(source)
            self.assertFalse(source.exists())


if __name__ == '__main__':
    unittest.main()
