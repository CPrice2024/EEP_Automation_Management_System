import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


class GitignoreSafetyTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('git'), 'git is required')
    def test_local_secrets_databases_and_dependencies_are_excluded(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temporary:
            repo = Path(temporary)
            subprocess.run(['git', 'init', '-q', str(repo)], check=True, capture_output=True)
            shutil.copyfile(root / '.gitignore', repo / '.gitignore')
            def ignored(path):
                result = subprocess.run(['git', '-C', str(repo), 'check-ignore', '-q', '--no-index', path])
                return result.returncode == 0

            for path in ('backend/.env', 'backend/eep_sems.db', 'backend/data.sqlite3-wal',
                         'backups/archive.db', 'test_deps_browser/library.py', 'auth_test_deps/library.py',
                         'frontend/node_modules/library.js', 'backend/server.key', 'IMPORT_SUMMARY.json',
                         'backend/main.py.stage12.bak', 'backend/main_stage4_backup.py',
                         'backend/main_before_stage10_20261126.py', 'frontend/src/App_stage4_backup.txt'):
                with self.subTest(path=path):
                    self.assertTrue(ignored(path))
            for path in ('backend/.env.example', 'backend/main.py', 'frontend/package-lock.json'):
                with self.subTest(path=path):
                    self.assertFalse(ignored(path))


if __name__ == '__main__':
    unittest.main()
