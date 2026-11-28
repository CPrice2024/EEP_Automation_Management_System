import sqlite3
import tempfile
import unittest
from contextlib import closing, contextmanager
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

import stage10_dispatch as dispatch
from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import initialize_test_flows
from local_auth.http_prototype import COOKIE
from local_auth.flows import login
from local_auth.mvp_preview import create_preview
from local_auth.mvp_sample import create_sample
from local_auth.scoped_dispatch import initialize_test_scopes


class SurveyorPhoneTests(unittest.TestCase):
    def test_registration_and_legacy_schema_refusal(self):
        for has_phone in (False, True):
            with self.subTest(has_phone=has_phone), tempfile.TemporaryDirectory() as tmp:
                data = Path(tmp) / 'test.db'
                with closing(sqlite3.connect(data)) as db, db:
                    db.execute('CREATE TABLE sems_dispatch_staff (staff_id TEXT, display_name TEXT, role TEXT, '
                               'team TEXT, active INTEGER, created_at TEXT' + (', phone TEXT' if has_phone else '') + ')')
                @contextmanager
                def connect():
                    with closing(sqlite3.connect(data)) as db, db:
                        db.row_factory = sqlite3.Row
                        yield db
                with patch.object(dispatch, 'conn', connect), patch.object(dispatch, 'db_init'), patch.object(dispatch, 'guard'):
                    payload = dispatch.StaffIn(display_name='Test person', role='SURVEYOR', phone='+251 911 234 567')
                    if has_phone:
                        result = dispatch.create_staff(payload)
                        self.assertEqual(result['phone'], '+251 911 234 567')
                        with connect() as db:
                            self.assertEqual(db.execute('SELECT phone FROM sems_dispatch_staff').fetchone()[0], payload.phone)
                    else:
                        with self.assertRaises(HTTPException) as error:
                            dispatch.create_staff(payload)
                        self.assertEqual(error.exception.status_code, 409)
                        dispatch.create_staff(dispatch.StaffIn(display_name='Legacy person', role='SURVEYOR'))
                    with self.assertRaises(HTTPException) as error:
                        dispatch.create_staff(dispatch.StaffIn(display_name='Test person', role='SURVEYOR', phone='123'))
                    self.assertEqual(error.exception.status_code, 422)

    def test_scoped_list_supports_old_and_new_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            auth, data, static = root / 'auth.db', root / 'data.db', root / 'dist'
            static.mkdir()
            (static / 'index.html').write_text('test')
            initialize_test_store(auth); initialize_test_flows(auth); initialize_test_scopes(auth)
            bootstrap_admin(auth, 'admin', 'administrator password')
            token = login(auth, 'admin', 'administrator password')
            create_sample(data)
            app = create_preview(auth, data, static, 'https://127.0.0.1:8443')
            with TestClient(app, base_url='https://127.0.0.1:8443') as client:
                client.cookies.set(COOKIE, token)
                self.assertEqual(client.get('/api/secure-dispatch/surveyors').json()['items'][0]['phone'], '')
                with closing(sqlite3.connect(data)) as db, db:
                    db.execute("ALTER TABLE sems_dispatch_staff ADD COLUMN phone TEXT NOT NULL DEFAULT ''")
                    db.execute("UPDATE sems_dispatch_staff SET phone='+251911234567'")
                self.assertEqual(client.get('/api/secure-dispatch/surveyors').json()['items'][0]['phone'], '+251911234567')


if __name__ == '__main__':
    unittest.main()
