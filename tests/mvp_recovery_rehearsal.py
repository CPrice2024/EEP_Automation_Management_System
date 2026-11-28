"""Rehearse SQLite backup and restore using disposable synthetic data only."""

from contextlib import closing
import sqlite3
import tempfile
from pathlib import Path


def copy_database(source: Path, destination: Path) -> None:
    # The caller supplies new paths inside a private temporary directory.
    with closing(sqlite3.connect(source)) as original, closing(sqlite3.connect(destination)) as copy:
        original.backup(copy)


def verify_database(path: Path) -> None:
    with closing(sqlite3.connect(path)) as connection:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()
        records = connection.execute("SELECT id, label FROM sample ORDER BY id").fetchall()
    if integrity != ("ok",) or records != [(1, "synthetic case"), (2, "synthetic surveyor")]:
        raise RuntimeError("Synthetic database restore verification failed")


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="eep_mvp_recovery_") as directory:
        root = Path(directory)
        source = root / "sample.db"
        backup = root / "sample_backup.db"
        restored = root / "sample_restored.db"
        with closing(sqlite3.connect(source)) as connection, connection:
            connection.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, label TEXT NOT NULL)")
            connection.executemany("INSERT INTO sample VALUES (?, ?)", [(1, "synthetic case"), (2, "synthetic surveyor")])
        copy_database(source, backup)
        verify_database(backup)
        copy_database(backup, restored)
        verify_database(restored)
    print("Synthetic SQLite backup and restore: passed")


if __name__ == "__main__":
    main()
