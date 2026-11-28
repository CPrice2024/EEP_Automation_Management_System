"""Staging configuration fails closed using source-only temporary copies."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_stage2_scoped_integration import BACKEND, MODULES, ROOT

CHILD = r'''
import os
from pathlib import Path
data = Path('eep_sems.db').resolve()
data.touch()
scenario = os.environ['SYNTHETIC_SCENARIO']
if scenario == 'partial':
    os.environ['EEP_STAGE2_AUTH_DB'] = str(Path('missing.db').resolve())
elif scenario == 'same':
    os.environ['EEP_STAGE2_AUTH_DB'] = str(data)
    os.environ['EEP_STAGE2_ORIGIN'] = 'https://test.local'
elif scenario == 'missing':
    os.environ['EEP_STAGE2_AUTH_DB'] = str(Path('missing.db').resolve())
    os.environ['EEP_STAGE2_ORIGIN'] = 'https://test.local'
try:
    import main
except RuntimeError:
    print('Invalid configuration rejected')
else:
    raise AssertionError('Invalid staging configuration was accepted')
assert data.read_bytes() == b'', 'Operational fixture was modified'
'''


class StagingConfigurationTests(unittest.TestCase):
    def test_partial_missing_and_same_database_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            for name in MODULES:
                shutil.copyfile(BACKEND / name, target / name)
            (target / 'local_auth').mkdir()
            for source in (BACKEND / 'local_auth').glob('*.py'):
                shutil.copyfile(source, target / 'local_auth' / source.name)
            env = {key: value for key, value in os.environ.items()
                   if not key.upper().startswith(('ARCGIS_', 'EEP_', 'STAGE10_'))}
            env['EEP_STAGE2_HOLD'] = '1'
            env['PYTHONDONTWRITEBYTECODE'] = '1'
            env['PYTHONPATH'] = os.pathsep.join([str(target), str(ROOT / 'auth_test_deps'), str(ROOT / 'test_deps')])
            for scenario in ('partial', 'same', 'missing'):
                with self.subTest(scenario=scenario):
                    env['SYNTHETIC_SCENARIO'] = scenario
                    result = subprocess.run([sys.executable, '-B', '-c', CHILD], cwd=target, env=env,
                                            capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertIn('configuration rejected', result.stdout)


if __name__ == '__main__':
    unittest.main()
