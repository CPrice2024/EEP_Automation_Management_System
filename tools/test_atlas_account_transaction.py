"""Exercise Atlas account creation using new, synthetic-only collections.

The collections are intentionally retained for inspection; this script never
reads or modifies existing application collections. Not an application launcher.
"""
import sys
from pathlib import Path
from uuid import uuid4

from dotenv import dotenv_values
from argon2 import PasswordHasher
from pymongo.errors import DuplicateKeyError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from atlas_client import open_atlas
from atlas_mvp_accounts import create_support_account, change_password, admin_reset_support_password
from atlas_mvp_sessions import login, logout, principal


class TestCollections:
    def __init__(self, database, prefix):
        self.auth_users = database[prefix + '_users']
        self.auth_security_events = database[prefix + '_audit']
        self.auth_sessions = database[prefix + '_sessions']
        self.auth_rate_limits = database[prefix + '_rate_limits']
        self.auth_password_resets = database[prefix + '_resets']
        self.auth_invitations = database[prefix + '_invitations']


def main():
    client = None
    try:
        settings = dotenv_values(Path(__file__).resolve().parents[1] / 'backend' / '.env')
        if settings.get('EEP_ATLAS_DATABASE') != 'eep_sems_mvp_test':
            raise ValueError('This test requires the dedicated MVP test database')
        client, database = open_atlas(environ=settings)
        prefix = 'mvp_account_test_' + uuid4().hex
        store = TestCollections(database, prefix)
        store.auth_users.create_index('username_key', unique=True, name='username_key_unique')
        store.auth_sessions.create_index('expires_at', expireAfterSeconds=0)
        store.auth_rate_limits.create_index('expires_at', expireAfterSeconds=0)
        store.auth_password_resets.create_index('used_at')
        store.auth_invitations.create_index('used_at')
        store.auth_users.insert_one({'_id': 'synthetic-admin', 'username_key': 'synthetic-admin',
                                     'role': 'ADMIN', 'active': True, 'credential_version':1,
                                     'password_hash':PasswordHasher().hash('synthetic admin password')})
        admin_token = login(client, store, 'synthetic-admin', 'synthetic admin password')
        user_id = create_support_account(client, store, admin_token,
                                         'synthetic@example.test', 'synthetic password for test')
        user = store.auth_users.find_one({'_id': user_id})
        audit = store.auth_security_events.find_one({'target_id': user_id})
        if not user or user.get('role') != 'IT_SUPPORT' or not user.get('password_hash', '').startswith('$argon2'):
            raise RuntimeError('Account verification failed')
        if not audit or audit.get('actor_id') != 'synthetic-admin':
            raise RuntimeError('Audit verification failed')
        session_token = login(client, store, 'synthetic@example.test', 'synthetic password for test')
        if principal(store, session_token) != (user_id, 'IT_SUPPORT'):
            raise RuntimeError('Session verification failed')
        try:
            create_support_account(client, store, session_token,
                                   'denied@example.test', 'synthetic password for test')
        except PermissionError:
            pass
        else:
            raise RuntimeError('Support account was allowed to create another account')
        change_password(client, store, session_token, 'synthetic password for test', 'synthetic replacement password')
        if principal(store, session_token) is not None:
            raise RuntimeError('Password change did not invalidate the old session')
        try:
            login(client, store, 'synthetic@example.test', 'synthetic password for test')
        except ValueError:
            pass
        else:
            raise RuntimeError('Old password was accepted after change')
        replacement_token = login(client, store, 'synthetic@example.test', 'synthetic replacement password')
        if not logout(store, replacement_token) or principal(store, replacement_token) is not None:
            raise RuntimeError('Session revocation failed')
        try:
            login(client, store, 'synthetic@example.test', 'incorrect synthetic password')
        except ValueError:
            pass
        else:
            raise RuntimeError('Invalid password was accepted')
        try:
            create_support_account(client, store, session_token,
                                   'denied@example.test', 'synthetic password for test')
        except PermissionError:
            pass
        else:
            raise RuntimeError('Unauthorized account creation was not rejected')
        if store.auth_users.count_documents({'username_key': 'denied@example.test'}) != 0:
            raise RuntimeError('Unauthorized record unexpectedly exists')
        try:
            create_support_account(client, store, admin_token,
                                   'SYNTHETIC@example.test', 'synthetic password for test')
        except DuplicateKeyError:
            pass
        else:
            raise RuntimeError('Duplicate account was not rejected')
        if store.auth_users.count_documents({'username_key': 'synthetic@example.test'}) != 1:
            raise RuntimeError('Duplicate account count is incorrect')
        if store.auth_security_events.count_documents({'event_type': 'IT_SUPPORT_CREATED'}) != 1:
            raise RuntimeError('Duplicate attempt left an audit record')
        reset_id = create_support_account(client, store, admin_token,
                                          'reset@example.test', 'synthetic original password')
        reset_token = login(client, store, 'reset@example.test', 'synthetic original password')
        admin_reset_support_password(client, store, admin_token, reset_id, 'synthetic reset password')
        if principal(store, reset_token) is not None:
            raise RuntimeError('Administrator reset did not revoke the session')
        try:
            login(client, store, 'reset@example.test', 'synthetic original password')
        except ValueError:
            pass
        else:
            raise RuntimeError('Password before administrator reset was accepted')
        reset_login = login(client, store, 'reset@example.test', 'synthetic reset password')
        if principal(store, reset_login) != (reset_id, 'IT_SUPPORT'):
            raise RuntimeError('Administrator reset login failed')
        if not store.auth_security_events.find_one({'target_id': reset_id, 'event_type': 'IT_SUPPORT_PASSWORD_RESET'}):
            raise RuntimeError('Administrator reset audit missing')
        print('Atlas synthetic account, login, password reset, and authorization: passed')
        print('Six new synthetic test collections were retained in eep_sems_mvp_test.')
    except Exception as error:
        # Do not print driver exceptions, connection strings, or document contents.
        print('Atlas account transaction test failed:', type(error).__name__)
        return 1
    finally:
        if client is not None:
            client.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
