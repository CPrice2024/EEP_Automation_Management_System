import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from local_auth.assignment_prototype import assign_case
from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import accept_invitation, create_invitation, initialize_test_flows, login
from local_auth.scoped_dispatch import (assign_case_scope, assign_staff_scope, create_scope,
                                        grant_scope, initialize_test_scopes)


class AssignmentPrototypeTests(unittest.TestCase):
    def test_assignment_requires_matching_scope_and_verified_actor(self):
        with tempfile.TemporaryDirectory() as tmp:
            auth, data = Path(tmp) / 'auth.db', Path(tmp) / 'data.db'
            initialize_test_store(auth); initialize_test_flows(auth); initialize_test_scopes(auth)
            bootstrap_admin(auth, 'admin', 'administrator password')
            admin = login(auth, 'admin', 'administrator password')
            user, invitation = create_invitation(auth, admin, 'support')
            accept_invitation(auth, invitation, 'support user password')
            support = login(auth, 'support', 'support user password')
            with closing(sqlite3.connect(data)) as db, db:
                db.executescript('''
                    CREATE TABLE sems_dispatch_cases(case_id TEXT PRIMARY KEY,status TEXT,updated_at TEXT);
                    CREATE TABLE sems_dispatch_staff(staff_id TEXT PRIMARY KEY,role TEXT,active INTEGER);
                    CREATE TABLE sems_dispatch_tasks(task_id TEXT PRIMARY KEY,case_id TEXT UNIQUE,surveyor_id TEXT,
                        assigned_by TEXT,assigned_at TEXT,due_at TEXT,task_status TEXT,response_channel TEXT,updated_at TEXT);
                    CREATE TABLE sems_dispatch_events(event_id TEXT PRIMARY KEY,case_id TEXT,task_id TEXT,
                        actor TEXT,event_type TEXT,note TEXT,evidence_reference TEXT,event_at TEXT);
                    INSERT INTO sems_dispatch_cases VALUES ('case-a','OPEN','old'),('case-b','OPEN','old');
                    INSERT INTO sems_dispatch_staff VALUES ('staff-a','SURVEYOR',1),('staff-b','SURVEYOR',1);
                ''')
            scope = create_scope(auth, admin, 'TEAM', 'A')
            grant_scope(auth, admin, user, scope)
            assign_case_scope(auth, data, admin, 'case-a', scope)
            assign_staff_scope(auth, data, admin, 'staff-a', scope)
            future = datetime.now(timezone.utc) + timedelta(days=1)
            with self.assertRaises(PermissionError):
                assign_case(auth, data, support, 'case-a', 'staff-b', future)
            with self.assertRaises(PermissionError):
                assign_case(auth, data, 'forged', 'case-a', 'staff-a', future)
            with self.assertRaises(ValueError):
                assign_case(auth, data, support, 'case-a', 'staff-a', datetime.now(timezone.utc) - timedelta(seconds=1))
            with closing(sqlite3.connect(data)) as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM sems_dispatch_tasks').fetchone()[0], 0)
            with closing(sqlite3.connect(data)) as db, db:
                db.execute("CREATE TRIGGER fail_event BEFORE INSERT ON sems_dispatch_events BEGIN SELECT RAISE(ABORT, 'test failure'); END")
            with self.assertRaises(sqlite3.IntegrityError):
                assign_case(auth, data, support, 'case-a', 'staff-a', future)
            with closing(sqlite3.connect(data)) as db, db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM sems_dispatch_tasks').fetchone()[0], 0)
                self.assertEqual(db.execute('SELECT status FROM sems_dispatch_cases WHERE case_id=?', ('case-a',)).fetchone()[0], 'OPEN')
                db.execute('DROP TRIGGER fail_event')
            task = assign_case(auth, data, support, 'case-a', 'staff-a', future)
            with closing(sqlite3.connect(data)) as db:
                self.assertEqual(db.execute('SELECT assigned_by FROM sems_dispatch_tasks WHERE task_id=?', (task,)).fetchone()[0], user)
                self.assertEqual(db.execute('SELECT actor FROM sems_dispatch_events WHERE task_id=?', (task,)).fetchone()[0], user)
                self.assertEqual(db.execute('SELECT status FROM sems_dispatch_cases WHERE case_id=?', ('case-a',)).fetchone()[0], 'ASSIGNED')
            with self.assertRaises(ValueError):
                assign_case(auth, data, support, 'case-a', 'staff-a', future)


if __name__ == '__main__':
    unittest.main()
