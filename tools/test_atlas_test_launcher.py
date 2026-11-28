"""Exercise a new synthetic persistent namespace without starting a server."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from dotenv import dotenv_values
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from atlas_client import open_atlas
from atlas_preview_http import create_atlas_test_app
from atlas_test_launcher import NamespacedStore, initialize_sample


def main():
    client = None
    try:
        settings = dotenv_values(Path(__file__).resolve().parents[1] / 'backend' / '.env')
        if settings.get('EEP_ATLAS_DATABASE') != 'eep_sems_mvp_test':
            raise ValueError('Dedicated test database required')
        client, database = open_atlas(environ=settings)
        store = NamespacedStore(database, 'check_' + uuid4().hex[:12])
        password = 'synthetic admin password'
        initialize_sample(database, store, password)
        try:
            initialize_sample(database, store, password)
        except ValueError:
            pass
        else:
            raise RuntimeError('Existing namespace was overwritten')
        app = create_atlas_test_app(client, store, origin='https://127.0.0.1:8443', sample_no_account_limit=True, sample_dispatch=True)
        origin = {'origin': 'https://127.0.0.1:8443'}
        with TestClient(app, base_url='https://127.0.0.1:8443') as browser:
            for _ in range(6):
                if browser.post('/auth/local/login', headers=origin,
                                json={'username': 'admin', 'password': 'incorrect synthetic password'}).status_code != 401:
                    raise RuntimeError('Incorrect password accepted')
            if browser.post('/auth/local/login', headers=origin, json={'username': 'admin', 'password': password}).status_code != 200:
                raise RuntimeError('Administrator login failed')
            headers = {**origin, 'x-csrf-token': browser.get('/auth/local/session').json()['csrf_token']}
            for path, expected in [('cases', 2), ('surveyors', 1), ('assets', 2), ('tasks', 1)]:
                response = browser.get('/api/secure-dispatch/' + path)
                if response.status_code != 200 or response.json()['total'] != expected:
                    raise RuntimeError('Sample dashboard read failed')
            invitation = browser.post('/auth/local/invitations', headers=headers,
                                      json={'username': 'support@example.test'})
            if invitation.status_code != 201:
                raise RuntimeError('Invitation failed')
            if browser.post('/auth/local/activate', headers=origin,
                            json={'token': invitation.json()['invitation_token'], 'password': 'synthetic support password'}).status_code != 200:
                raise RuntimeError('Activation failed')
            scope_id = browser.get('/api/secure-dispatch/scopes').json()['items'][0]['id']
            user_id = invitation.json()['user_id']
            if browser.post(f'/api/secure-dispatch/scopes/{scope_id}/grants/{user_id}', headers=headers).status_code != 200:
                raise RuntimeError('Support scope assignment failed')
            recovery = browser.post('/auth/local/admin-recovery-code', headers=headers,
                                    json={'current_password': password})
            if recovery.status_code != 200:
                raise RuntimeError('Recovery issuance failed')
            recovery_payload = {'token': recovery.json()['recovery_code'], 'password': 'synthetic recovered password'}
            if browser.post('/auth/local/recover-admin', headers=origin, json=recovery_payload).status_code != 200:
                raise RuntimeError('Recovery redemption failed')
            if browser.post('/auth/local/recover-admin', headers=origin, json=recovery_payload).status_code != 400:
                raise RuntimeError('Recovery replay accepted')
            if browser.get('/auth/local/session').status_code != 401:
                raise RuntimeError('Recovery did not revoke administrator session')
        restarted = create_atlas_test_app(client, store, origin='https://127.0.0.1:8443', sample_no_account_limit=True, sample_dispatch=True)
        with TestClient(restarted, base_url='https://127.0.0.1:8443') as browser:
            if browser.post('/auth/local/login', headers=origin,
                            json={'username': 'support@example.test', 'password': 'synthetic support password'}).status_code != 200:
                raise RuntimeError('Support account did not persist')
            support_headers = {**origin, 'x-csrf-token': browser.get('/auth/local/session').json()['csrf_token']}
            cases = browser.get('/api/secure-dispatch/cases').json()['items']
            open_case = next(item for item in cases if item['status'] == 'OPEN')
            scopes = browser.get('/api/preview/surveyor-scopes').json()['items']
            registered = browser.post('/api/preview/surveyors', headers=support_headers,
                                      json={'display_name': 'Synthetic reviewer', 'phone': '+251911234567', 'scope_id': scopes[0]['id']})
            if registered.status_code != 201:
                raise RuntimeError('Sample surveyor registration failed')
            assignment = browser.post('/api/preview/assignments', headers=support_headers,
                json={'case_id': open_case['case_id'], 'surveyor_id': registered.json()['staff_id'],
                      'due_at': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()})
            if assignment.status_code != 201:
                raise RuntimeError('Sample assignment failed')
            progress = browser.post('/api/preview/task-progress', headers=support_headers,
                json={'task_id': assignment.json()['task_id'], 'action': 'ACKNOWLEDGE', 'evidence': '', 'note': ''})
            if progress.status_code != 200 or progress.json()['status'] != 'ACKNOWLEDGED':
                raise RuntimeError('Sample progress failed')
            history = browser.get(f"/api/secure-dispatch/cases/{open_case['case_id']}/events")
            if history.status_code != 200 or history.json()['total'] != 2:
                raise RuntimeError('Sample history failed')
        print('Atlas synthetic launcher initialization, restart persistence and administrator recovery: passed')
        print('A new synthetic test namespace was retained in eep_sems_mvp_test.')
    except Exception as error:
        print('Atlas synthetic launcher test failed:', type(error).__name__)
        return 1
    finally:
        if client is not None:
            client.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
