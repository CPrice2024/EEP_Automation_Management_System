import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import accept_invitation, create_invitation, initialize_test_flows, login


class InvitationAuditTests(unittest.TestCase):
    def test_invitation_records_verified_issuer_and_token_authorized_acceptance(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'isolated.db'
            initialize_test_store(path)
            initialize_test_flows(path)
            admin = bootstrap_admin(path, 'admin', 'administrator password')
            session = login(path, 'admin', 'administrator password')
            target, token = create_invitation(path, session, 'support')
            accept_invitation(path, token, 'support user password')
            with closing(sqlite3.connect(path)) as db:
                events = db.execute('SELECT actor_id,target_id,event_type FROM auth_event_targets ORDER BY rowid').fetchall()
            self.assertEqual(events, [(admin, target, 'IT_SUPPORT_INVITED'),
                                      ('INVITATION_TOKEN', target, 'INVITATION_ACCEPTED')])
            self.assertNotIn(token, str(events))
            self.assertNotIn(session, str(events))


if __name__ == '__main__':
    unittest.main()
