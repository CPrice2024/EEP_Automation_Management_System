"""Verify staging mode against copied source and a synthetic database only."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / 'backend'
MODULES = ('main.py', 'staging_security.py', 'arcgis_oauth.py', 'relationship_registry.py',
           'stage7_reporting.py', 'stage8_governance.py', 'stage9_acceptance.py',
           'stage10_dispatch.py', 'stage12_routing.py', 'stage13_response.py',
           'stage14_fieldmap.py', 'addis_reference_api.py', 'stage_reconciliation.py')

CHILD = r'''
import hashlib
import sqlite3
import threading
from contextlib import closing
from pathlib import Path
from fastapi.testclient import TestClient
import requests

def forbidden(*args, **kwargs):
    raise AssertionError('Unexpected ArcGIS network request')
requests.post = forbidden

path = Path('eep_sems.db')
with closing(sqlite3.connect(path)) as db, db:
    db.execute('CREATE TABLE sentinel(value TEXT)')
    db.execute("INSERT INTO sentinel VALUES ('synthetic fixture')")
before = hashlib.sha256(path.read_bytes()).hexdigest()
import main
assert hashlib.sha256(path.read_bytes()).hexdigest() == before, 'Import changed database'
from local_auth.bootstrap import initialize_test_store, bootstrap_admin
from local_auth.flows import initialize_test_flows
from local_auth.http_prototype import create_auth_router
auth_db = Path('isolated_auth.db')
initialize_test_store(auth_db)
initialize_test_flows(auth_db)
bootstrap_admin(auth_db, 'admin', 'administrator password')
main.app.include_router(create_auth_router(auth_db, 'https://test.local'))
with TestClient(main.app, base_url='https://test.local') as client:
    assert not any(t.name == 'ArcGIS-demo-poller' for t in threading.enumerate()), 'Poller started'
    assert client.post('/auth/local/login', headers={'origin':'https://test.local'},
                       json={'username':'admin','password':'administrator password'}).status_code == 200
    for method, url in [('GET','/api/submissions'), ('POST','/api/submissions'),
                        ('GET','/auth/arcgis/callback'), ('GET','/docs')]:
        assert client.request(method, url).status_code == 423, (method, url)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before, 'Startup or held request changed database'
assert hashlib.sha256(path.read_bytes()).hexdigest() == before, 'Shutdown changed database'
print('Staging hold, startup and poller checks passed')
'''


class IsolatedStartupTests(unittest.TestCase):
    def test_opt_in_staging_does_not_initialize_db_or_start_poller(self):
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
            env['STAGE10_DEMO_WRITES'] = '1'
            env['PYTHONDONTWRITEBYTECODE'] = '1'
            env['PYTHONPATH'] = os.pathsep.join([str(target), str(ROOT / 'auth_test_deps'), str(ROOT / 'test_deps')])
            result = subprocess.run([sys.executable, '-B', '-c', CHILD], cwd=target, env=env,
                                    capture_output=True, text=True, timeout=90)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('startup and poller checks passed', result.stdout)


if __name__ == '__main__':
    unittest.main()
