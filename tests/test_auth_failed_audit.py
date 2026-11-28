import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import initialize_test_flows, login


class FailedLoginAuditTests(unittest.TestCase):
    def test_failure_does_not_claim_a_verified_identity_or_store_credentials(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'isolated.db'
            initialize_test_store(path)
            initialize_test_flows(path)
            bootstrap_admin(path, 'admin', 'administrator password')
            with self.assertRaises(ValueError):
                login(path, 'admin', 'wrong password example')
            with closing(sqlite3.connect(path)) as db:
                events = db.execute("SELECT actor_id,event_type FROM auth_security_events WHERE event_type='LOGIN_FAILED'").fetchall()
            self.assertEqual(events, [('UNAUTHENTICATED', 'LOGIN_FAILED')])
            self.assertNotIn('wrong password example', str(events))


if __name__ == '__main__':
    unittest.main()
