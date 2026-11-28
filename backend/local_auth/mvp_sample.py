"""Create a new synthetic read-only MVP preview dataset; never use real data."""
import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path


def create_sample(path: Path, *, include_phone: bool = False):
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript('''
            CREATE TABLE submissions(id TEXT PRIMARY KEY,asset_code TEXT NOT NULL,asset_type TEXT NOT NULL,
                substation TEXT NOT NULL,bay_code TEXT,voltage_kv REAL,latitude REAL,longitude REAL,
                status TEXT NOT NULL,created_at TEXT NOT NULL);
            INSERT INTO submissions VALUES ('SAMPLE-ASSET','SAMPLE-001','equipment','Sample substation',
                'Sample bay',132,8.98,38.75,'REVIEW_REQUIRED','2026-01-01');
            INSERT INTO submissions VALUES ('SAMPLE-ASSET-2','SAMPLE-002','equipment','Sample substation',
                'Sample bay',132,8.99,38.76,'PASSED','2026-01-02');
            CREATE TABLE sems_dispatch_cases(case_id TEXT PRIMARY KEY,submission_id TEXT,rule_code TEXT,
                title TEXT,category TEXT,priority TEXT,status TEXT,created_at TEXT,updated_at TEXT);
            CREATE TABLE sems_dispatch_staff(staff_id TEXT PRIMARY KEY,display_name TEXT,role TEXT,
                team TEXT,active INTEGER,created_at TEXT);
            CREATE TABLE sems_dispatch_tasks(task_id TEXT PRIMARY KEY,case_id TEXT,surveyor_id TEXT,
                assigned_by TEXT,assigned_at TEXT,due_at TEXT,task_status TEXT,response_channel TEXT,updated_at TEXT);
            CREATE TABLE sems_dispatch_events(event_id TEXT PRIMARY KEY,case_id TEXT,task_id TEXT,event_type TEXT,
                actor TEXT,note TEXT,evidence_reference TEXT,event_at TEXT);
            CREATE TABLE sems_asset_relationships(relationship_guid TEXT PRIMARY KEY,from_asset_guid TEXT NOT NULL,
                to_asset_guid TEXT NOT NULL,relationship_type TEXT NOT NULL,verification_status TEXT NOT NULL,created_at TEXT NOT NULL);
            INSERT INTO sems_asset_relationships VALUES ('sample-link','SAMPLE-ASSET','SAMPLE-ASSET-2',
                'SAMPLE_CONNECTION','DRAFT','2026-01-01');
            CREATE TABLE sample_reference_review(record_id TEXT PRIMARY KEY,kind TEXT NOT NULL,asset_id TEXT NOT NULL,
                label TEXT NOT NULL,detail TEXT NOT NULL,status TEXT NOT NULL);
            INSERT INTO sample_reference_review VALUES
                ('sample-line','transmission_line','SAMPLE-ASSET','Sample transmission line','Sample reference linked to a case asset','UNVERIFIED'),
                ('sample-finding','reference_qc','SAMPLE-ASSET','Sample reference finding','Review source details','REVIEW_REQUIRED'),
                ('sample-match','reconciliation','SAMPLE-ASSET','Sample candidate','Possible reference match; human review required','CANDIDATE');
            INSERT INTO sems_dispatch_cases VALUES
                ('11111111-1111-4111-8111-111111111111','SAMPLE-ASSET','SAMPLE-QC',
                 'Sample case','DESK_REVIEW','LOW','ASSIGNED','2026-01-01','2026-01-01');
            INSERT INTO sems_dispatch_cases VALUES
                ('55555555-5555-4555-8555-555555555555','SAMPLE-ASSET-2','SAMPLE-QC',
                 'Sample open case','FIELD_REVISIT','LOW','OPEN','2026-01-02','2026-01-02');
            INSERT INTO sems_dispatch_staff VALUES
                ('22222222-2222-4222-8222-222222222222','Sample surveyor','SURVEYOR','Sample team',1,'2026-01-01');
            INSERT INTO sems_dispatch_tasks VALUES
                ('33333333-3333-4333-8333-333333333333','11111111-1111-4111-8111-111111111111',
                 '22222222-2222-4222-8222-222222222222','Sample actor','2026-01-01',
                 '2026-02-01','ASSIGNED','PORTAL','2026-01-01');
            INSERT INTO sems_dispatch_events VALUES
                ('44444444-4444-4444-8444-444444444444','11111111-1111-4111-8111-111111111111','33333333-3333-4333-8333-333333333333',
                 'ASSIGNED','Sample actor','Synthetic demonstration event','','2026-01-01');
        ''')
        if include_phone:
            db.execute("ALTER TABLE sems_dispatch_staff ADD COLUMN phone TEXT NOT NULL DEFAULT ''")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        create_sample(args.database)
    except FileExistsError:
        parser.error('Database already exists; refusing to overwrite it')
    print('Created a new synthetic sample database.')


if __name__ == '__main__':
    main()
