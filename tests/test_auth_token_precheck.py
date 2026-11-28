import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.bootstrap import initialize_test_store
from local_auth.flows import accept_invitation, accept_support_reset, initialize_test_flows


class TokenPrecheckTests(unittest.TestCase):
    def test_invalid_tokens_do_not_trigger_password_hashing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'test.db'
            initialize_test_store(path)
            initialize_test_flows(path)
            with patch('local_auth.flows._password_hasher') as hasher:
                for action in (accept_invitation, accept_support_reset):
                    with self.assertRaises(ValueError):
                        action(path, 'not-a-valid-token', 'a sufficiently long password')
                hasher.hash.assert_not_called()


if __name__ == '__main__':
    unittest.main()
