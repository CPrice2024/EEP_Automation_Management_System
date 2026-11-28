"""Recovery tool tests use temporary synthetic databases only."""

import importlib.util
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path


spec = importlib.util.spec_from_file_location("mvp_sqlite_recovery", Path(__file__).resolve().parents[1] / "tools" / "mvp_sqlite_recovery.py")
recovery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recovery)


class RecoveryTests(unittest.TestCase):
    def test_backup_and_restore_include_committed_wal_data(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, backup, restored = (root / name for name in ("source.db", "backup.db", "restored.db"))
            with closing(sqlite3.connect(source)) as db:
                db.execute("PRAGMA journal_mode=WAL")
                db.execute("CREATE TABLE records (value TEXT)")
                db.execute("INSERT INTO records VALUES ('synthetic')")
                db.commit()
                recovery.snapshot(source, backup)
                recovery.snapshot(backup, restored)
                with closing(sqlite3.connect(restored)) as check:
                    self.assertEqual(check.execute("SELECT value FROM records").fetchall(), [("synthetic",)])

    def test_refuses_existing_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, destination = root / "source.db", root / "existing.db"
            with closing(sqlite3.connect(source)) as db:
                db.execute("CREATE TABLE records (value TEXT)")
            destination.write_bytes(b"leave untouched")
            with self.assertRaises(FileExistsError):
                recovery.snapshot(source, destination)
            self.assertEqual(destination.read_bytes(), b"leave untouched")

    def test_missing_or_invalid_source_does_not_create_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            destination = root / "destination.db"
            with self.assertRaises(FileNotFoundError):
                recovery.snapshot(root / "missing.db", destination)
            invalid = root / "invalid.db"
            invalid.write_bytes(b"not sqlite")
            with self.assertRaises(sqlite3.DatabaseError):
                recovery.snapshot(invalid, destination)
            self.assertFalse(destination.exists())


if __name__ == "__main__":
    unittest.main()
