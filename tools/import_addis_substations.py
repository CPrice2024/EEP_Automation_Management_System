"""Import unassigned, unverified Addis substations into the local Atlas preview.

This explicit one-time operation reads the existing reference database in
read-only mode. It never changes source records or creates case/scope links.
"""
import argparse
import json
import math
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'backend' / 'addis_power_reference.db'
SOURCE_TYPE = 'ADDIS_UNVERIFIED_REFERENCE'


def prepare_records(rows, source_hash, now):
    if len(rows) != 31 or not re.fullmatch(r'[0-9a-fA-F]{64}', source_hash or ''):
        raise ValueError('Expected 31 records and a source SHA-256')
    records, keys = [], set()
    for row in rows:
        code = (row['substation_guid'] or '').strip()
        name = (row['substation_name'] or '').strip()
        lat, lon = row['latitude'], row['longitude']
        if (not code or code in keys or not name or row['import_status'] != 'UNVERIFIED'
                or isinstance(lat, bool) or isinstance(lon, bool)
                or not isinstance(lat, (float, int)) or not isinstance(lon, (float, int))
                or not math.isfinite(lat) or not math.isfinite(lon)
                or not -90 <= lat <= 90 or not -180 <= lon <= 180 or (lat == 0 and lon == 0)):
            raise ValueError('Reference contains invalid, duplicate, or verified records')
        original = json.loads(row['source_json'])
        if not isinstance(original, dict):
            raise ValueError('Original reference data is invalid')
        keys.add(code)
        record_id = str(uuid5(NAMESPACE_URL, 'eep:addis-reference:substation:' + code))
        records.append({'_id': record_id, 'id': record_id,
            'asset_code': code, 'asset_type': 'substation', 'substation': name,
            'latitude': lat, 'longitude': lon, 'voltage_kv': None, 'status': 'UNVERIFIED',
            'source_type': SOURCE_TYPE, 'source_sha256': source_hash.lower(),
            'source_row': row['source_row'], 'source_guid': code,
            'source_region': row['eep_region'], 'source_data': original, 'created_at': now})
    return records


def read_source(path=SOURCE):
    if not path.is_file():
        raise ValueError('Reference source not found')
    with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True) as db:
        db.row_factory = sqlite3.Row
        source = db.execute("SELECT value FROM source_meta WHERE key='sha256'").fetchone()
        rows = db.execute('SELECT * FROM ref_substations ORDER BY source_row').fetchall()
        return prepare_records(rows, source[0] if source else '', datetime.now(timezone.utc))


def import_records(client, collection, records):
    """Insert atomically; a matching prior import is a no-op and conflicts abort."""
    def operation(session):
        ids = [record['id'] for record in records]
        codes = [record['asset_code'] for record in records]
        existing = list(collection.find({'$or': [{'id': {'$in': ids}},
                                                   {'asset_code': {'$in': codes}}]}, session=session))
        expected = {record['id']: record for record in records}
        found = set()
        for item in existing:
            record = expected.get(item.get('id'))
            if (not record or item['id'] in found or any(item.get(field) != record[field]
                    for field in ('_id', 'asset_code', 'source_type', 'source_sha256', 'source_guid',
                                  'source_row', 'substation', 'latitude', 'longitude', 'status', 'source_data'))):
                raise ValueError('Existing data conflicts with the reference import')
            found.add(item['id'])
        pending = [record for record in records if record['id'] not in found]
        if pending:
            collection.insert_many(pending, ordered=True, session=session)
        return len(pending), len(found)
    with client.start_session() as session:
        return session.with_transaction(operation)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true', help='Write to the specified preview workspace')
    args = parser.parse_args()
    records = read_source()
    print(f'Validated {len(records)} unverified reference substations; no team assignments.')
    if not args.execute:
        print('Dry run only; no database connection or changes.')
        return
    from dotenv import dotenv_values
    from atlas_client import open_atlas
    settings = dotenv_values(ROOT / 'backend' / '.env')
    if settings.get('EEP_ATLAS_DATABASE') != 'eep_sems_mvp_test':
        raise ValueError('Expected the explicitly selected Atlas test database')
    client = None
    try:
        client, database = open_atlas(environ=settings)
        prefix = 'mvp_preview_pitchdemo_'
        if not database[prefix + 'metadata'].find_one({'_id': 'bootstrap', 'state': 'ready'}):
            raise ValueError('The selected preview workspace is not initialized')
        inserted, existing = import_records(client, database[prefix + 'assets'], records)
        print(f'Import complete: {inserted} inserted, {existing} already present. No team assignments created.')
    finally:
        if client is not None:
            client.close()


if __name__ == '__main__':
    main()
