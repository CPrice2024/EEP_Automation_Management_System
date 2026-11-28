"""Exercise Atlas HTTP sign-in and scoped reads with retained synthetic data."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from argon2 import PasswordHasher
from dotenv import dotenv_values
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from atlas_client import open_atlas
from atlas_preview_http import create_atlas_test_app


class TestCollections:
    def __init__(self, database, prefix):
        for name in ('auth_users', 'auth_sessions', 'auth_security_events', 'auth_rate_limits',
                     'auth_scopes', 'auth_scope_grants', 'auth_case_scopes', 'cases', 'auth_staff_scopes', 'staff',
                     'auth_invitations', 'auth_password_resets', 'assets', 'tasks'):
            setattr(self, name, database[prefix + '_' + name])


def main():
    client = None
    try:
        settings = dotenv_values(Path(__file__).resolve().parents[1] / 'backend' / '.env')
        if settings.get('EEP_ATLAS_DATABASE') != 'eep_sems_mvp_test':
            raise ValueError('Dedicated MVP test database required')
        client, database = open_atlas(environ=settings)
        store = TestCollections(database, 'mvp_http_test_' + uuid4().hex)
        store.auth_sessions.create_index('expires_at', expireAfterSeconds=0)
        store.auth_rate_limits.create_index('expires_at', expireAfterSeconds=0)
        store.auth_security_events.create_index('event_type')
        store.auth_invitations.create_index('expires_at', expireAfterSeconds=0)
        store.auth_password_resets.create_index('expires_at', expireAfterSeconds=0)
        store.auth_users.create_index('username_key', unique=True)
        store.auth_scopes.create_index('kind')
        store.auth_scope_grants.create_index([('user_id', 1), ('scope_id', 1)], unique=True)
        store.auth_case_scopes.create_index([('case_id', 1), ('scope_id', 1)], unique=True)
        store.auth_staff_scopes.create_index([('staff_id', 1), ('scope_id', 1)], unique=True)
        password = 'synthetic preview password'
        store.auth_users.insert_many([{'_id': key, 'username': key, 'username_key': key,
                                       'password_hash': PasswordHasher().hash(password), 'role': role,
                                       'active': True, 'credential_version': 1}
                                      for key, role in [('admin', 'ADMIN'), ('support', 'IT_SUPPORT')]])
        store.auth_scope_grants.insert_one({'user_id': 'support', 'scope_id': 'team-a'})
        store.auth_case_scopes.insert_many([{'case_id': 'case-a', 'scope_id': 'team-a'},
                                            {'case_id': 'case-b', 'scope_id': 'team-b'}])
        store.cases.insert_many([{'case_id': 'case-a', 'submission_id': 'asset-a', 'title': 'Sample A', 'created_at': '2026-01-01'},
                                 {'case_id': 'case-b', 'submission_id': 'asset-b', 'title': 'Sample B', 'created_at': '2026-01-02'}])
        store.assets.insert_many([{'id': 'asset-a', 'asset_code': 'A', 'status': 'PASSED', 'created_at': '2026-01-01'},
                                  {'id': 'asset-b', 'asset_code': 'B', 'status': 'REVIEW_REQUIRED', 'created_at': '2026-01-02'}])
        store.auth_staff_scopes.insert_many([{'staff_id': 'staff-a', 'scope_id': 'team-a'},
                                             {'staff_id': 'staff-b', 'scope_id': 'team-b'}])
        store.staff.insert_many([{'staff_id': 'staff-a', 'display_name': 'Sample A', 'role': 'SURVEYOR'},
                                 {'staff_id': 'staff-b', 'display_name': 'Sample B', 'role': 'SURVEYOR'}])
        now = datetime.now(timezone.utc)
        store.tasks.insert_many([{'task_id': 'task-a', 'case_id': 'case-a', 'surveyor_id': 'staff-a',
                                  'assigned_at': now, 'due_at': now - timedelta(days=1), 'task_status': 'ASSIGNED'},
                                 {'task_id': 'task-cross', 'case_id': 'case-a', 'surveyor_id': 'staff-b',
                                  'assigned_at': now, 'due_at': now + timedelta(days=1), 'task_status': 'ASSIGNED'}])
        app = create_atlas_test_app(client, store, origin='https://127.0.0.1:8443')
        origin = {'origin': 'https://127.0.0.1:8443'}
        for name, expected in [('admin', 2), ('support', 1)]:
            with TestClient(app, base_url='https://127.0.0.1:8443') as browser:
                response = browser.post('/auth/local/login', headers=origin,
                                        json={'username': name, 'password': password})
                if response.status_code != 200:
                    raise RuntimeError('Login failed')
                session = browser.get('/auth/local/session')
                if session.status_code != 200:
                    raise RuntimeError('Session failed')
                for resource in ('cases', 'surveyors', 'assets'):
                    response = browser.get('/api/secure-dispatch/' + resource)
                    if response.status_code != 200 or response.json()['total'] != expected:
                        raise RuntimeError('Scoped read failed')
                tasks = browser.get('/api/secure-dispatch/tasks')
                if tasks.status_code != 200 or tasks.json()['total'] != expected:
                    raise RuntimeError('Scoped task read failed')
                headers = {**origin, 'x-csrf-token': session.json()['csrf_token']}
                if browser.post('/auth/local/logout', headers=headers).status_code != 200:
                    raise RuntimeError('Logout failed')
                if browser.get('/auth/local/session').status_code != 401:
                    raise RuntimeError('Session was not revoked')
        with TestClient(app, base_url='https://127.0.0.1:8443') as admin:
            if admin.post('/auth/local/login', headers=origin, json={'username': 'admin', 'password': password}).status_code != 200:
                raise RuntimeError('Administrator login failed')
            csrf = admin.get('/auth/local/session').json()['csrf_token']
            headers = {**origin, 'x-csrf-token': csrf}
            invitation = admin.post('/auth/local/invitations', headers=headers,
                                    json={'username': 'new-support@example.test'})
            if invitation.status_code != 201:
                raise RuntimeError('Support invitation failed')
            account_id = invitation.json()['user_id']
            activation = {'token': invitation.json()['invitation_token'], 'password': password}
            if admin.post('/auth/local/activate', headers=origin, json=activation).status_code != 200:
                raise RuntimeError('Support activation failed')
            if admin.post('/auth/local/activate', headers=origin, json=activation).status_code != 400:
                raise RuntimeError('Invitation replay was accepted')
            scope = admin.post('/api/secure-dispatch/scopes', headers=headers,
                               json={'kind': 'TEAM', 'label': 'Synthetic team'})
            if scope.status_code != 201:
                raise RuntimeError('Scope creation failed')
            scope_id = scope.json()['id']
            for resource, subject in [('grants', account_id), ('cases', 'case-a'), ('surveyors', 'staff-a')]:
                if admin.post(f'/api/secure-dispatch/scopes/{scope_id}/{resource}/{subject}', headers=headers).status_code != 200:
                    raise RuntimeError('Scope mapping failed')
            accounts = admin.get('/auth/local/accounts')
            if accounts.status_code != 200 or password in accounts.text or 'password_hash' in accounts.text:
                raise RuntimeError('Account listing failed')
            if store.auth_security_events.count_documents({'actor_id': 'admin', 'scope_id': scope_id}) != 4:
                raise RuntimeError('Scope audit failed')
            with TestClient(app, base_url='https://127.0.0.1:8443') as support:
                response = support.post('/auth/local/login', headers=origin,
                                        json={'username': 'new-support@example.test', 'password': password})
                if response.status_code != 200:
                    raise RuntimeError('New support login failed')
                if support.get('/auth/local/accounts').status_code != 403:
                    raise RuntimeError('Support access to accounts was not denied')
                if support.get('/api/secure-dispatch/cases').json()['total'] != 1:
                    raise RuntimeError('New support scope filtering failed')
                if support.get('/api/secure-dispatch/surveyors').json()['total'] != 1:
                    raise RuntimeError('New support surveyor scope filtering failed')
                if support.get('/api/secure-dispatch/assets?status=REVIEW_REQUIRED').json()['total'] != 0:
                    raise RuntimeError('Out-of-scope asset was exposed')
                if support.get('/api/secure-dispatch/tasks?overdue=true').json()['total'] != 1:
                    raise RuntimeError('Scoped overdue task read failed')
                reset = admin.post(f'/auth/local/accounts/{account_id}/reset', headers=headers)
                if reset.status_code != 200 or support.get('/auth/local/session').status_code != 401:
                    raise RuntimeError('Password reset did not revoke the session')
                new_password = 'synthetic replacement password'
                reset_payload = {'token': reset.json()['reset_token'], 'password': new_password}
                if admin.post('/auth/local/reset', headers=origin, json=reset_payload).status_code != 200:
                    raise RuntimeError('Password reset failed')
                if admin.post('/auth/local/reset', headers=origin, json=reset_payload).status_code != 400:
                    raise RuntimeError('Reset replay was accepted')
                if support.post('/auth/local/login', headers=origin,
                                json={'username': 'new-support@example.test', 'password': new_password}).status_code != 200:
                    raise RuntimeError('Reset password login failed')
                if admin.post(f'/auth/local/accounts/{account_id}/deactivate', headers=headers).status_code != 200:
                    raise RuntimeError('Account deactivation failed')
                if support.get('/auth/local/session').status_code != 401:
                    raise RuntimeError('Deactivation did not revoke the session')
                if store.auth_scope_grants.count_documents({'user_id': account_id}) != 0:
                    raise RuntimeError('Deactivation retained scope grants')
                invitation = admin.post(f'/auth/local/accounts/{account_id}/reinvite', headers=headers)
                if invitation.status_code != 200:
                    raise RuntimeError('Reinvitation failed')
                if admin.post('/auth/local/activate', headers=origin,
                              json={'token': invitation.json()['invitation_token'], 'password': password}).status_code != 200:
                    raise RuntimeError('Reactivation failed')
        print('Atlas HTTP invitation, reset, deactivation, reactivation and scoped access: passed')
        print('Fourteen synthetic test collections were retained in eep_sems_mvp_test.')
    except Exception as error:
        print('Atlas HTTP preview test failed:', type(error).__name__)
        return 1
    finally:
        if client is not None:
            client.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
