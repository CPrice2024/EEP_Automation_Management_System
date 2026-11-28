import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient
from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import accept_invitation, create_invitation, initialize_test_flows, login
from local_auth.http_prototype import COOKIE, csrf_for_session
from local_auth.mvp_preview import create_preview
from local_auth.mvp_sample import create_sample
from local_auth.scoped_dispatch import create_scope, grant_scope, initialize_test_scopes


class PreviewSurveyorRegistrationTests(unittest.TestCase):
    def test_sample_only_scoped_registration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            auth, data, static = root / 'auth.db', root / 'sample.db', root / 'dist'
            static.mkdir(); (static / 'index.html').write_text('sample')
            initialize_test_store(auth); initialize_test_flows(auth); initialize_test_scopes(auth)
            bootstrap_admin(auth, 'admin', 'administrator password')
            admin = login(auth, 'admin', 'administrator password')
            user, invite = create_invitation(auth, admin, 'support')
            accept_invitation(auth, invite, 'support user password')
            support = login(auth, 'support', 'support user password')
            create_sample(data, include_phone=True)
            allowed = create_scope(auth, admin, 'TEAM', 'Sample team')
            other = create_scope(auth, admin, 'REGION', 'Other region')
            grant_scope(auth, admin, user, allowed)
            origin = 'https://127.0.0.1:8443'
            headers = {'origin':origin, 'x-csrf-token':csrf_for_session(support)}
            body = {'display_name':'Sample person', 'phone':'+251 911 234 567', 'scope_id':allowed}
            with TestClient(create_preview(auth, data, static, origin), base_url=origin) as client:
                client.cookies.set(COOKIE, support)
                self.assertEqual(client.post('/api/preview/surveyors', headers=headers, json=body).status_code, 423)
            with TestClient(create_preview(auth, data, static, origin, assignment_demo=True), base_url=origin) as client:
                self.assertEqual(client.get('/api/preview/surveyor-scopes').status_code, 401)
                client.cookies.set(COOKIE, support)
                self.assertEqual([s['id'] for s in client.get('/api/preview/surveyor-scopes').json()['items']], [allowed])
                self.assertEqual(client.post('/api/preview/surveyors', headers={'origin':origin}, json=body).status_code, 403)
                self.assertEqual(client.post('/api/preview/surveyors', headers=headers, json={**body,'scope_id':other}).status_code, 403)
                self.assertEqual(client.post('/api/preview/surveyors', headers=headers, json={**body,'phone':'abc1234'}).status_code, 422)
                self.assertEqual(client.post('/api/preview/surveyors', headers=headers, json={**body,'actor':'forged'}).status_code, 422)
                result = client.post('/api/preview/surveyors', headers=headers, json=body)
                self.assertEqual(result.status_code, 201, result.text)
                self.assertTrue(result.json()['sample_only'])
                people = client.get('/api/secure-dispatch/surveyors').json()['items']
                self.assertEqual([(p['display_name'],p['phone']) for p in people], [('Sample person', '+251 911 234 567')])
            with closing(sqlite3.connect(auth)) as db:
                audit = db.execute("SELECT actor_id,subject_id FROM auth_scope_audit WHERE action='SAMPLE_SURVEYOR_REGISTERED'").fetchone()
                self.assertEqual(audit, (user, result.json()['staff_id']))


if __name__ == '__main__':
    unittest.main()
