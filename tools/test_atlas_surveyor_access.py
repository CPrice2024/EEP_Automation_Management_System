"""Verify surveyor scope isolation using fresh, retained synthetic collections."""
import hashlib
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from dotenv import dotenv_values

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from atlas_client import open_atlas
from atlas_mvp_surveyors import list_surveyors


class TestCollections:
    def __init__(self, database, prefix):
        for name in ('auth_users', 'auth_sessions', 'auth_scope_grants', 'auth_staff_scopes', 'staff'):
            setattr(self, name, database[prefix + '_' + name])


def main():
    client = None
    try:
        settings = dotenv_values(Path(__file__).resolve().parents[1] / 'backend' / '.env')
        if settings.get('EEP_ATLAS_DATABASE') != 'eep_sems_mvp_test':
            raise ValueError('Dedicated MVP test database required')
        client, database = open_atlas(environ=settings)
        store = TestCollections(database, 'mvp_surveyor_test_' + uuid4().hex)
        now = datetime.now(timezone.utc)
        tokens = {'admin': 'synthetic admin token', 'support': 'synthetic support token'}
        store.auth_users.insert_many([{'_id': role, 'role': value, 'active': True, 'credential_version': 1}
                                     for role, value in [('admin', 'ADMIN'), ('support', 'IT_SUPPORT')]])
        store.auth_sessions.insert_many([{'_id': hashlib.sha256(token.encode()).hexdigest(), 'user_id': role,
                                         'credential_version': 1, 'revoked': False,
                                         'expires_at': now + timedelta(minutes=5)}
                                        for role, token in tokens.items()])
        store.auth_scope_grants.insert_one({'user_id': 'support', 'scope_id': 'team-a'})
        store.auth_staff_scopes.insert_many([{'staff_id': 'staff-a', 'scope_id': 'team-a'},
                                             {'staff_id': 'staff-b', 'scope_id': 'team-b'}])
        store.staff.insert_many([{'staff_id': 'staff-a', 'display_name': 'Synthetic A', 'role': 'SURVEYOR'},
                                 {'staff_id': 'staff-b', 'display_name': 'Synthetic B', 'role': 'SURVEYOR'},
                                 {'staff_id': 'staff-c', 'display_name': 'Synthetic C', 'role': 'OTHER'}])
        admin = list_surveyors(client, store, tokens['admin'])
        support = list_surveyors(client, store, tokens['support'])
        if admin['total'] != 2 or support['total'] != 1 or support['items'][0]['staff_id'] != 'staff-a':
            raise RuntimeError('Role or scope filtering failed')
        store.auth_sessions.update_one({'_id': hashlib.sha256(tokens['support'].encode()).hexdigest()},
                                       {'$set': {'revoked': True}})
        try:
            list_surveyors(client, store, tokens['support'])
        except PermissionError:
            pass
        else:
            raise RuntimeError('Revoked session was accepted')
        print('Atlas synthetic surveyor role and scope checks: passed')
        print('Five new synthetic collections were retained in eep_sems_mvp_test.')
    except Exception as error:
        print('Atlas surveyor access test failed:', type(error).__name__)
        return 1
    finally:
        if client is not None:
            client.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
