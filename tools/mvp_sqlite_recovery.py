"""Create and verify SQLite snapshots at explicitly chosen, new paths."""

import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path


def readonly(path: Path) -> sqlite3.Connection:
    path = path.resolve(strict=True)
    if not path.is_file():
        raise ValueError("Source must be an existing SQLite file")
    return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=15)


def check_integrity(db: sqlite3.Connection) -> None:
    result = db.execute("PRAGMA integrity_check").fetchall()
    if result != [("ok",)]:
        raise ValueError("SQLite integrity check failed")


def snapshot(source: Path, destination: Path) -> None:
    """Copy source using SQLite's backup API; never overwrite a destination."""
    with closing(readonly(source)) as original:
        check_integrity(original)
        # Exclusive creation avoids accidentally replacing existing files.
        fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        with closing(sqlite3.connect(destination, timeout=15)) as copy:
            original.backup(copy)
            check_integrity(copy)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="existing source or backup database")
    parser.add_argument("destination", type=Path, help="new destination file; never overwritten")
    args = parser.parse_args()
    try:
        snapshot(args.source, args.destination)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"Recovery copy failed: {error}\nA newly created incomplete destination may require manual review.\n")
    print("SQLite copy created and integrity checked. Verify representative records and workflows separately.")


if __name__ == "__main__":
    main()
