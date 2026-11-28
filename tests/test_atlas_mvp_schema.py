import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from atlas_mvp_schema import create_test_indexes, is_unexpired


class AtlasSchemaTests(unittest.TestCase):
    def test_explicit_index_setup_includes_unique_users_and_scope_links(self):
        db = MagicMock()
        create_test_indexes(db)
        db.auth_users.create_index.assert_called_once_with('username_key', unique=True, name='username_key_unique')
        db.auth_scope_grants.create_index.assert_called_once_with([('user_id', 1), ('scope_id', 1)], unique=True, name='scope_grant_unique')
        db.auth_sessions.create_index.assert_called_once_with('expires_at', expireAfterSeconds=0, name='sessions_expire')

    def test_expired_tokens_are_rejected_without_waiting_for_ttl_cleanup(self):
        now = datetime.now(timezone.utc)
        self.assertFalse(is_unexpired(None, now))
        self.assertFalse(is_unexpired(now, now))
        self.assertTrue(is_unexpired(now + timedelta(seconds=1), now))


if __name__ == '__main__':
    unittest.main()
