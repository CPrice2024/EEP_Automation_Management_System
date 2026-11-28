"""Exercise the real registered routes using copied code and synthetic data.

No .env, operational database, backup or GIS data is copied or opened.
The child process is isolated so import-time initialization uses temp paths.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / 'backend'
MODULES = ('main.py', 'staging_security.py', 'arcgis_oauth.py', 'relationship_registry.py', 'stage7_reporting.py',
           'stage8_governance.py', 'stage9_acceptance.py', 'stage10_dispatch.py',
           'stage12_routing.py', 'stage13_response.py', 'stage14_fieldmap.py',
           'addis_reference_api.py', 'stage_reconciliation.py')

CHILD = r'''
from pathlib import Path
import hashlib
import re
import requests
from fastapi.testclient import TestClient

def network_forbidden(*args, **kwargs):
    raise AssertionError('Network use is forbidden in this isolated test')
requests.post = network_forbidden

import main
from local_auth.bootstrap import initialize_test_store, bootstrap_admin
from local_auth.flows import initialize_test_flows
from local_auth.http_prototype import create_auth_router
from local_auth.staging_hold import StagingOperationalHold

auth_db = Path('isolated_auth.db').resolve()
initialize_test_store(auth_db)
initialize_test_flows(auth_db)
bootstrap_admin(auth_db, 'admin', 'administrator password')
original_paths = main.app.openapi()['paths']
main.app.include_router(create_auth_router(auth_db, 'https://test.local'))
held = StagingOperationalHold(main.app)
count = 0
with TestClient(held, base_url='https://test.local') as client:
    operational_db = Path('eep_sems.db')
    before = hashlib.sha256(operational_db.read_bytes()).hexdigest()
    result = client.post('/auth/local/login', headers={'origin':'https://test.local'},
                         json={'username':'admin','password':'administrator password'})
    assert result.status_code == 200, result.status_code
    assert client.get('/auth/local/session').status_code == 200
    for template, operations in original_paths.items():
        path = re.sub(r'\{[^}]+\}', 'synthetic-id', template)
        for method in operations:
            if method not in {'get', 'post', 'put', 'patch', 'delete', 'head', 'options', 'trace'}:
                continue
            result = client.request(method, path, follow_redirects=False)
            assert result.status_code == 423, (method, path, result.status_code)
            count += 1
    for path in ('/docs', '/redoc', '/openapi.json', '/docs/oauth2-redirect'):
        assert client.get(path, follow_redirects=False).status_code == 423, path
    assert hashlib.sha256(operational_db.read_bytes()).hexdigest() == before, 'Blocked requests changed the test database'
assert count >= 65, count
print('Isolated application route/method checks passed:', count)
'''


class IsolatedRealAppHoldTests(unittest.TestCase):
    def test_all_registered_operational_routes_are_held(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            for name in MODULES:
                shutil.copyfile(BACKEND / name, target / name)
            (target / 'local_auth').mkdir()
            for source in (BACKEND / 'local_auth').glob('*.py'):
                shutil.copyfile(source, target / 'local_auth' / source.name)
            env = {key: value for key, value in os.environ.items()
                   if not key.upper().startswith(('ARCGIS_', 'EEP_', 'STAGE10_'))}
            env['PYTHONDONTWRITEBYTECODE'] = '1'
            env['PYTHONPATH'] = os.pathsep.join([str(target), str(ROOT / 'auth_test_deps'), str(ROOT / 'test_deps')])
            result = subprocess.run([sys.executable, '-B', '-c', CHILD], cwd=target,
                                    env=env, capture_output=True, text=True, timeout=90)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('route/method checks passed', result.stdout)


if __name__ == '__main__':
    unittest.main()
