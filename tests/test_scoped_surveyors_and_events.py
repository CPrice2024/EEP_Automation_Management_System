import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import accept_invitation, create_invitation, initialize_test_flows, login
from local_auth.http_prototype import COOKIE
from local_auth.scoped_dispatch import (assign_case_scope, assign_staff_scope, create_scope,
                                        create_scoped_dispatch_router, grant_scope,
                                        initialize_test_scopes, remove_staff_scope)


class ScopedSurveyorTests(unittest.TestCase):
    def test_surveyor_and_history_access_respects_explicit_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            auth, data = Path(tmp) / 'auth.db', Path(tmp) / 'data.db'
            initialize_test_store(auth)
            initialize_test_flows(auth)
            initialize_test_scopes(auth)
            bootstrap_admin(auth, 'admin', 'administrator password')
            admin = login(auth, 'admin', 'administrator password')
            user, invitation = create_invitation(auth, admin, 'support')
            accept_invitation(auth, invitation, 'support user password')
            support = login(auth, 'support', 'support user password')
            with closing(sqlite3.connect(data)) as db, db:
                db.executescript('''
                    CREATE TABLE sems_dispatch_staff(staff_id TEXT PRIMARY KEY,display_name TEXT,role TEXT,team TEXT,active INTEGER,created_at TEXT);
                    CREATE TABLE sems_dispatch_cases(case_id TEXT PRIMARY KEY);
                    CREATE TABLE sems_dispatch_events(event_id TEXT PRIMARY KEY,case_id TEXT,event_type TEXT,actor TEXT,note TEXT,evidence_reference TEXT,event_at TEXT);
                    INSERT INTO sems_dispatch_staff VALUES ('staff-a','A','SURVEYOR','unverified text',1,'2026-01-01');
                    INSERT INTO sems_dispatch_staff VALUES ('staff-b','B','SURVEYOR','unverified text',1,'2026-01-01');
                    INSERT INTO sems_dispatch_staff VALUES ('staff-c','C','SUPERVISOR','',1,'2026-01-01');
                    INSERT INTO sems_dispatch_cases VALUES ('case-a');
                    INSERT INTO sems_dispatch_cases VALUES ('case-b');
                    INSERT INTO sems_dispatch_events VALUES ('event-a','case-a','SUBMIT','unverified actor','','','2026-01-01');
                    INSERT INTO sems_dispatch_events VALUES ('event-b','case-b','SUBMIT','private actor','','','2026-01-01');
                ''')
            team_a = create_scope(auth, admin, 'TEAM', 'Team A')
            team_b = create_scope(auth, admin, 'TEAM', 'Team B')
            grant_scope(auth, admin, user, team_a)
            assign_staff_scope(auth, data, admin, 'staff-a', team_a)
            assign_staff_scope(auth, data, admin, 'staff-b', team_b)
            assign_case_scope(auth, data, admin, 'case-a', team_a)
            assign_case_scope(auth, data, admin, 'case-b', team_b)
            with self.assertRaises(ValueError):
                assign_staff_scope(auth, data, admin, 'staff-c', team_a)
            app = FastAPI()
            app.include_router(create_scoped_dispatch_router(auth, data))
            with TestClient(app, base_url='https://test.local') as client:
                client.cookies.set(COOKIE, support)
                result = client.get('/api/secure-dispatch/surveyors')
                self.assertEqual(result.status_code, 200)
                self.assertEqual([row['staff_id'] for row in result.json()['items']], ['staff-a'])
                history = client.get('/api/secure-dispatch/cases/case-a/events')
                self.assertEqual(history.status_code, 200)
                self.assertFalse(history.json()['actor_identities_verified'])
                self.assertEqual(history.json()['items'][0]['event_id'], 'event-a')
                self.assertEqual(client.get('/api/secure-dispatch/cases/case-b/events').status_code, 404)
                self.assertEqual(client.get('/api/secure-dispatch/cases/missing/events').status_code, 404)
                remove_staff_scope(auth, admin, 'staff-a', team_a)
                self.assertEqual(client.get('/api/secure-dispatch/surveyors').json()['total'], 0)
                client.cookies.set(COOKIE, admin)
                self.assertEqual(client.get('/api/secure-dispatch/surveyors').json()['total'], 2)
                self.assertEqual(client.get('/api/secure-dispatch/cases/case-b/events').json()['total'], 1)


if __name__ == '__main__':
    unittest.main()
