import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import accept_invitation, create_invitation, initialize_test_flows, login
from local_auth.http_prototype import csrf_for_session
from local_auth.mvp_preview import create_preview
from local_auth.mvp_sample import create_sample
from local_auth.scoped_dispatch import assign_case_scope, assign_staff_scope, create_scope, grant_scope, initialize_test_scopes


class AssignmentPreviewTests(unittest.TestCase):
    def test_assignment_http_security_and_sample_transaction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            auth, data, static = root / 'auth.db', root / 'sample.db', root / 'dist'
            static.mkdir(); (static / 'index.html').write_text('test')
            initialize_test_store(auth); initialize_test_flows(auth); initialize_test_scopes(auth)
            bootstrap_admin(auth, 'admin', 'administrator password')
            admin = login(auth, 'admin', 'administrator password')
            user, invitation = create_invitation(auth, admin, 'support')
            accept_invitation(auth, invitation, 'support user password')
            support = login(auth, 'support', 'support user password')
            create_sample(data)
            case = '55555555-5555-4555-8555-555555555555'
            staff = '22222222-2222-4222-8222-222222222222'
            scope = create_scope(auth, admin, 'TEAM', 'Sample')
            grant_scope(auth, admin, user, scope)
            assign_staff_scope(auth, data, admin, staff, scope)
            origin = 'https://127.0.0.1:8443'
            due = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
            body = {'case_id': case, 'surveyor_id': staff, 'due_at': due}
            headers = {'origin': origin, 'x-csrf-token': csrf_for_session(support)}
            default = create_preview(auth, data, static, origin)
            with TestClient(default, base_url=origin) as client:
                self.assertEqual(client.post('/api/preview/assignments', json=body, headers=headers).status_code, 423)
            app = create_preview(auth, data, static, origin, assignment_demo=True)
            with TestClient(app, base_url=origin) as client:
                self.assertEqual(client.get('/api/preview/assignment-status').json(), {'sample_only': True})
                self.assertEqual(client.post('/api/preview/assignments', json=body, headers=headers).status_code, 401)
                client.cookies.set('__Host-eep_session', support)
                self.assertEqual(client.post('/api/preview/assignments', json=body, headers={'origin':origin}).status_code, 403)
                self.assertEqual(client.post('/api/preview/assignments', json=body, headers={**headers,'origin':'https://evil.test'}).status_code, 403)
                self.assertEqual(client.post('/api/preview/assignments', json=body, headers=headers).status_code, 403)
                assign_case_scope(auth, data, admin, case, scope)
                self.assertEqual(client.post('/api/preview/assignments', json={**body,'actor':'forged'}, headers=headers).status_code, 422)
                assigned = client.post('/api/preview/assignments', json=body, headers=headers)
                self.assertEqual(assigned.status_code, 201, assigned.text)
                self.assertEqual(assigned.headers['cache-control'], 'no-store')
                self.assertTrue(assigned.json()['sample_only'])
                self.assertEqual(client.post('/api/preview/assignments', json=body, headers=headers).status_code, 409)
                tasks = client.get('/api/secure-dispatch/tasks').json()['items']
                self.assertEqual(len(tasks), 1)
                self.assertEqual(tasks[0]['assigned_by'], user)
                self.assertEqual(client.get('/api/dispatch/cases').status_code, 423)
            with closing(sqlite3.connect(data)) as db:
                self.assertEqual(db.execute('SELECT actor FROM sems_dispatch_events WHERE case_id=?', (case,)).fetchone()[0], user)


if __name__ == '__main__':
    unittest.main()
