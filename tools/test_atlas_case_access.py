"""Test scoped Atlas reads with new synthetic collections; retain them for review."""
import hashlib
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from dotenv import dotenv_values

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from atlas_client import open_atlas
from atlas_mvp_cases import list_cases


class TestCollections:
    def __init__(self, database, prefix):
        for name in ('auth_users', 'auth_sessions', 'auth_scope_grants', 'auth_case_scopes', 'cases'):
            setattr(self, name, database[prefix + '_' + name])


def main():
    client = None
    try:
        settings = dotenv_values(Path(__file__).resolve().parents[1] / 'backend' / '.env')
        if settings.get('EEP_ATLAS_DATABASE') != 'eep_sems_mvp_test':
            raise ValueError('Dedicated MVP test database required')
        client, database = open_atlas(environ=settings)
        store = TestCollections(database, 'mvp_case_test_' + uuid4().hex)
        now = datetime.now(timezone.utc)
        tokens = {'admin':'synthetic admin token', 'support':'synthetic support token'}
        store.auth_users.insert_many([{'_id':role, 'role':value, 'active':True, 'credential_version':1}
                                     for role, value in [('admin','ADMIN'), ('support','IT_SUPPORT')]])
        store.auth_sessions.insert_many([{'_id':hashlib.sha256(token.encode()).hexdigest(), 'user_id':role,
            'credential_version':1, 'revoked':False, 'expires_at':now + timedelta(minutes=5)}
            for role, token in tokens.items()])
        store.auth_scope_grants.insert_one({'user_id':'support', 'scope_id':'team-a'})
        store.auth_case_scopes.insert_many([{'case_id':'case-a', 'scope_id':'team-a'},
                                            {'case_id':'case-b', 'scope_id':'team-b'}])
        store.cases.insert_many([{'case_id':'case-a', 'title':'Synthetic A', 'created_at':'2026-01-01'},
                                 {'case_id':'case-b', 'title':'Synthetic B', 'created_at':'2026-01-02'}])
        admin = list_cases(client, store, tokens['admin'])
        support = list_cases(client, store, tokens['support'])
        if admin['total'] != 2 or support['total'] != 1 or support['items'][0]['case_id'] != 'case-a':
            raise RuntimeError('Role or scope filtering failed')
        store.auth_sessions.update_one({'_id':hashlib.sha256(tokens['support'].encode()).hexdigest()}, {'$set':{'revoked':True}})
        try:
            list_cases(client, store, tokens['support'])
        except PermissionError:
            pass
        else:
            raise RuntimeError('Revoked session was accepted')
        print('Atlas synthetic administrator and scoped IT Support case reads: passed')
        print('Five new synthetic collections were retained in eep_sems_mvp_test.')
    except Exception as error:
        print('Atlas case access test failed:', type(error).__name__)
        return 1
    finally:
        if client is not None: client.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
