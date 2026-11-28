import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.bootstrap import bootstrap_admin, initialize_test_store
from local_auth.flows import (accept_invitation, create_invitation, deactivate_support,
                              initialize_test_flows, login, reissue_support_invitation)
from local_auth.scoped_dispatch import create_scope, grant_scope, initialize_test_scopes


class ScopeDeactivationTests(unittest.TestCase):
    def test_reactivation_does_not_restore_old_grants(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'auth.db'
            initialize_test_store(path)
            initialize_test_flows(path)
            initialize_test_scopes(path)
            admin_id = bootstrap_admin(path, 'admin', 'administrator password')
            admin = login(path, 'admin', 'administrator password')
            user_id, invitation = create_invitation(path, admin, 'support')
            accept_invitation(path, invitation, 'support user password')
            scope = create_scope(path, admin, 'TEAM', 'Synthetic team')
            grant_scope(path, admin, user_id, scope)
            deactivate_support(path, admin, user_id)
            invitation = reissue_support_invitation(path, admin, user_id)
            accept_invitation(path, invitation, 'new support user password')
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM auth_scope_grants WHERE user_id=?', (user_id,)).fetchone()[0], 0)
                self.assertEqual(db.execute("SELECT actor_id,scope_id,subject_id FROM auth_scope_audit WHERE action='SCOPE_REVOKED_ON_DEACTIVATION'").fetchone(),
                                 (admin_id, scope, user_id))


if __name__ == '__main__':
    unittest.main()
