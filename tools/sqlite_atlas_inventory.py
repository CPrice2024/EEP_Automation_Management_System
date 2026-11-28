"""Inspect SQLite structure for Atlas planning; never read or transfer records.

The report describes schema only. It does not infer an Atlas mapping or connect
to MongoDB. The input must be an existing database supplied explicitly.
"""
import argparse
import json
import sqlite3
from pathlib import Path


def _quote(identifier):
    return '"' + identifier.replace('"', '""') + '"'


def inspect_schema(path):
    source = Path(path).resolve(strict=True)
    if not source.is_file():
        raise ValueError('Source must be a database file')
    # mode=ro retains normal WAL visibility. Do not use immutable=1 on a live DB.
    connection = sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)
    try:
        connection.execute('PRAGMA query_only=ON')
        connection.execute('BEGIN')
        tables = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        result = []
        for (name,) in tables:
            quoted = _quote(name)
            columns = connection.execute(f'PRAGMA table_info({quoted})').fetchall()
            foreign_keys = connection.execute(f'PRAGMA foreign_key_list({quoted})').fetchall()
            indexes = connection.execute(f'PRAGMA index_list({quoted})').fetchall()
            result.append({
                'table': name,
                'columns': [{'name': row[1], 'sqlite_type': row[2],
                             'not_null': bool(row[3]), 'has_default': row[4] is not None,
                             'primary_key_position': row[5]} for row in columns],
                'foreign_keys': [{'group': row[0], 'position': row[1], 'target_table': row[2],
                                  'from_column': row[3], 'to_column': row[4],
                                  'on_update': row[5], 'on_delete': row[6]} for row in foreign_keys],
                'indexes': [{'name': row[1], 'unique': bool(row[2]),
                             'origin': row[3], 'partial': bool(row[4]),
                             'columns': [part[2] for part in connection.execute(
                                 f'PRAGMA index_info({_quote(row[1])})').fetchall()]}
                            for row in indexes],
            })
        return {'format': 'sqlite-schema-inventory-v1', 'tables': result,
                'note': 'Schema only; mappings and data ownership require review.'}
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database', type=Path, help='Existing SQLite database to inspect read-only')
    args = parser.parse_args()
    try:
        print(json.dumps(inspect_schema(args.database), indent=2))
    except (OSError, ValueError, sqlite3.Error):
        parser.exit(1, 'Unable to inspect the supplied SQLite database. No records were transferred.\n')


if __name__ == '__main__':
    main()
