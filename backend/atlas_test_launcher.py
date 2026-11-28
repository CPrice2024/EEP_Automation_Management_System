"""Local-only Atlas dashboard test launcher; synthetic test database only.

This is an experimental preview, not a migration or deployment tool. Existing
SQLite and ArcGIS data are never read or modified.
"""
import argparse
import getpass
import re
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from argon2 import PasswordHasher
from dotenv import dotenv_values
from fastapi.staticfiles import StaticFiles

from atlas_client import open_atlas
from atlas_mvp_schema import create_test_indexes
from atlas_preview_http import create_atlas_test_app


_COLLECTIONS = ('auth_users', 'auth_sessions', 'auth_security_events', 'auth_rate_limits',
                'auth_scopes', 'auth_scope_grants', 'auth_case_scopes', 'cases', 'auth_staff_scopes',
                'staff', 'auth_invitations', 'auth_password_resets', 'auth_admin_recovery',
                'assets', 'asset_relationships', 'reference_review', 'tasks', 'case_events', 'metadata')


class NamespacedStore:
    def __init__(self, database, namespace):
        if not re.fullmatch(r'[a-z][a-z0-9_]{2,30}', namespace):
            raise ValueError('Use a namespace of 3 to 31 lowercase letters, digits or underscores')
        self.prefix = 'mvp_preview_' + namespace + '_'
        for name in _COLLECTIONS:
            setattr(self, name, database[self.prefix + name])


def initialize_sample(database, store, password):
    if not 12 <= len(password) <= 1024:
        raise ValueError('Password must contain between 12 and 1024 characters')
    if any(name.startswith(store.prefix) for name in database.list_collection_names()):
        raise ValueError('Namespace already exists; it will not be overwritten')
    store.metadata.insert_one({'_id': 'bootstrap', 'state': 'initializing'})
    create_test_indexes(store)
    store.auth_security_events.create_index('event_type')
    store.auth_scopes.create_index('kind')
    store.auth_users.insert_one({'_id': str(uuid4()), 'username': 'admin', 'username_key': 'admin',
        'password_hash': PasswordHasher().hash(password), 'role': 'ADMIN', 'active': True,
        'credential_version': 1, 'created_at': datetime.now(timezone.utc)})
    scope_id, case_id, staff_id, asset_id, task_id, open_case_id, open_asset_id = (str(uuid4()) for _ in range(7))
    now = datetime.now(timezone.utc)
    store.auth_scopes.insert_one({'_id': scope_id, 'kind': 'TEAM', 'label': 'Sample team'})
    store.auth_case_scopes.insert_many([{'scope_id': scope_id, 'case_id': case_id},
                                        {'scope_id': scope_id, 'case_id': open_case_id}])
    store.auth_staff_scopes.insert_one({'scope_id': scope_id, 'staff_id': staff_id})
    store.cases.insert_one({'case_id': case_id, 'submission_id': asset_id, 'title': 'Sample case',
        'category': 'FIELD_REVISIT', 'rule_code': 'SAMPLE', 'priority': 'LOW', 'status': 'ASSIGNED',
        'created_at': now, 'updated_at': now})
    store.cases.insert_one({'case_id': open_case_id, 'submission_id': open_asset_id, 'title': 'Sample open case',
        'category': 'FIELD_REVISIT', 'rule_code': 'SAMPLE', 'priority': 'LOW', 'status': 'OPEN',
        'created_at': now, 'updated_at': now})
    store.staff.insert_one({'staff_id': staff_id, 'display_name': 'Sample surveyor', 'role': 'SURVEYOR',
        'phone': '', 'team': 'Sample team', 'active': True, 'created_at': now})
    store.assets.insert_one({'id': asset_id, 'asset_code': 'SAMPLE-001', 'asset_type': 'equipment',
        'substation': 'Sample substation', 'bay_code': 'Sample bay', 'voltage_kv': 132,
        'latitude': 8.98, 'longitude': 38.75, 'status': 'REVIEW_REQUIRED', 'created_at': now})
    store.assets.insert_one({'id': open_asset_id, 'asset_code': 'SAMPLE-002', 'asset_type': 'equipment',
        'substation': 'Sample substation', 'bay_code': 'Sample bay', 'voltage_kv': 132,
        'latitude': 8.99, 'longitude': 38.76, 'status': 'PASSED', 'created_at': now})
    store.asset_relationships.insert_one({'relationship_guid': str(uuid4()),
        'from_asset_guid': asset_id, 'to_asset_guid': open_asset_id,
        'relationship_type': 'SAMPLE_CONNECTION', 'verification_status': 'DRAFT', 'created_at': now})
    store.reference_review.insert_many([
        {'record_id': str(uuid4()), 'kind': 'transmission_line', 'asset_id': asset_id, 'label': 'Sample transmission line', 'detail': 'Sample reference linked to a case asset', 'status': 'UNVERIFIED'},
        {'record_id': str(uuid4()), 'kind': 'reference_qc', 'asset_id': asset_id, 'label': 'Sample reference finding', 'detail': 'Review source details', 'status': 'REVIEW_REQUIRED'},
        {'record_id': str(uuid4()), 'kind': 'reconciliation', 'asset_id': asset_id, 'label': 'Sample candidate', 'detail': 'Possible reference match; human review required', 'status': 'CANDIDATE'},
    ])
    store.tasks.insert_one({'task_id': task_id, 'case_id': case_id, 'surveyor_id': staff_id,
        'assigned_by': 'Sample actor', 'assigned_at': now, 'due_at': now + timedelta(days=7),
        'task_status': 'ASSIGNED', 'response_channel': 'PORTAL', 'updated_at': now})
    store.case_events.insert_one({'event_id': str(uuid4()), 'case_id': case_id, 'task_id': task_id,
        'event_type': 'ASSIGNED', 'actor': 'Sample actor', 'note': 'Synthetic sample',
        'evidence_reference': '', 'event_at': now})
    store.metadata.update_one({'_id': 'bootstrap', 'state': 'initializing'}, {'$set': {'state': 'ready'}})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--namespace', required=True)
    parser.add_argument('--initialize', action='store_true', help='Create a new synthetic namespace; never overwrites')
    parser.add_argument('--frontend', required=True, type=Path)
    parser.add_argument('--openssl', required=True, type=Path)
    parser.add_argument('--port', type=int, default=8443)
    args = parser.parse_args(argv)
    if not (args.frontend / 'index.html').is_file() or not args.openssl.is_file() or not 1 <= args.port <= 65535:
        parser.error('A built frontend and OpenSSL executable are required')
    settings = dotenv_values(Path(__file__).resolve().parent / '.env')
    if settings.get('EEP_ATLAS_DATABASE') != 'eep_sems_mvp_test':
        parser.error('The dedicated eep_sems_mvp_test database is required')
    client = None
    try:
        client, database = open_atlas(environ=settings)
        store = NamespacedStore(database, args.namespace)
        if args.initialize:
            print('Create a temporary synthetic test administrator password. Do not use a real EEP password.')
            password = getpass.getpass('Initial administrator password: ')
            if password != getpass.getpass('Confirm password: '):
                raise ValueError('Passwords do not match')
            initialize_sample(database, store, password)
        if not store.metadata.find_one({'_id': 'bootstrap', 'state': 'ready'}):
            raise ValueError('Namespace is not initialized or initialization was incomplete')
        app = create_atlas_test_app(client, store, origin=f'https://127.0.0.1:{args.port}',
                                    sample_no_account_limit=True, sample_dispatch=True)
        app.mount('/', StaticFiles(directory=args.frontend, html=True), name='frontend')
        with tempfile.TemporaryDirectory(prefix='eep-atlas-test-cert-') as tmp:
            cert, key = Path(tmp) / 'cert.pem', Path(tmp) / 'key.pem'
            subprocess.run([str(args.openssl), 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                '-keyout', str(key), '-out', str(cert), '-days', '1', '-subj', '/CN=127.0.0.1',
                '-addext', 'subjectAltName=IP:127.0.0.1'], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print('Atlas TEST preview: synthetic data only. Accounts persist in the named test namespace.')
            print(f'Open https://127.0.0.1:{args.port} and sign in as admin.')
            print('The browser will warn about the self-signed LOCAL test certificate. Press Ctrl+C to stop.')
            import uvicorn
            uvicorn.run(app, host='127.0.0.1', port=args.port, ssl_certfile=str(cert), ssl_keyfile=str(key),
                        proxy_headers=False, access_log=False)
    except (ValueError, OSError, subprocess.CalledProcessError):
        print('Atlas test preview could not start. Check the namespace, password, certificate tool and test database configuration.')
        return 1
    except Exception:
        print('Atlas test preview could not start: test database or server unavailable.')
        return 1
    finally:
        if client is not None:
            client.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
