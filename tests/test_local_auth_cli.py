import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing, redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.bootstrap_cli import main


class BootstrapCLITests(unittest.TestCase):
    def test_new_database_without_printing_password(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'isolated.db'
            output = StringIO()
            with patch('local_auth.bootstrap_cli.getpass.getpass', side_effect=['unique password for test'] * 2), redirect_stdout(output):
                main(['--database', str(path), '--username', 'admin'])
            self.assertNotIn('unique password for test', output.getvalue())
            with closing(sqlite3.connect(path)) as db:
                role, password_hash = db.execute('SELECT role,password_hash FROM auth_users').fetchone()
                tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertEqual(role, 'ADMIN')
            self.assertNotIn('unique password for test', password_hash)
            self.assertTrue({'auth_scopes', 'auth_scope_grants', 'auth_case_scopes',
                             'auth_staff_scopes', 'auth_scope_audit'}.issubset(tables))

    def test_existing_file_is_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'existing.db'
            path.write_bytes(b'existing data')
            with patch('local_auth.bootstrap_cli.getpass.getpass', side_effect=['unique password for test'] * 2), redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit):
                    main(['--database', str(path), '--username', 'admin'])
            self.assertEqual(path.read_bytes(), b'existing data')

    def test_mismatched_passwords_do_not_create_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'isolated.db'
            with patch('local_auth.bootstrap_cli.getpass.getpass', side_effect=['first long password', 'second long password']), redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit):
                    main(['--database', str(path), '--username', 'admin'])
            self.assertFalse(path.exists())


if __name__ == '__main__':
    unittest.main()
