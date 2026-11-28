import sqlite3
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.abuse import reserve_redemption
from local_auth.bootstrap import initialize_test_store
from local_auth.flows import initialize_test_flows


class RedemptionLimitTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'isolated.db'
        initialize_test_store(self.path)
        initialize_test_flows(self.path)

    def test_token_limit_is_shared_and_token_is_not_stored(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(lambda _: reserve_redemption(self.path, 'activate', 'secret-token', now=100), range(8)))
        self.assertEqual(sum(outcomes), 5)
        with closing(sqlite3.connect(self.path)) as db:
            stored = db.execute('SELECT token_hash FROM auth_redemption_attempts').fetchall()
        self.assertEqual(len(stored), 5)
        self.assertNotIn('secret-token', str(stored))
        self.assertTrue(reserve_redemption(self.path, 'activate', 'secret-token', now=160))

    def test_global_limit_and_separate_actions(self):
        for number in range(30):
            self.assertTrue(reserve_redemption(self.path, 'reset', f'token-{number}', now=100))
        self.assertFalse(reserve_redemption(self.path, 'reset', 'new-token', now=100))
        self.assertTrue(reserve_redemption(self.path, 'activate', 'new-token', now=100))

    def test_missing_store_raises_instead_of_allowing(self):
        missing_schema = Path(self.temp.name) / 'empty.db'
        with closing(sqlite3.connect(missing_schema)):
            pass
        with self.assertRaises(sqlite3.Error):
            reserve_redemption(missing_schema, 'reset', 'token')


if __name__ == '__main__':
    unittest.main()
