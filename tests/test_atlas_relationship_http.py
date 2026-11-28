import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from fastapi.testclient import TestClient
from atlas_preview_http import create_atlas_test_app


class RelationshipHttpTests(unittest.TestCase):
    @patch('atlas_preview_http.atlas_mvp_relationships.list_relationships')
    def test_read_requires_session_scope_and_has_no_write_route(self, reader):
        with TestClient(create_atlas_test_app(MagicMock(), MagicMock(),
                        origin='https://127.0.0.1:8443'),
                        base_url='https://127.0.0.1:8443') as client:
            path = '/api/secure-dispatch/asset-relationships'
            self.assertEqual(client.get(path).status_code, 401)
            client.cookies.set('__Host-eep_session', 'synthetic-token')
            reader.return_value = {'items': [], 'total': 0}
            self.assertEqual(client.get(path).status_code, 200)
            reader.side_effect = PermissionError('No operating scope assigned')
            self.assertEqual(client.get(path).status_code, 403)
            self.assertEqual(client.post(path).status_code, 405)


if __name__ == '__main__':
    unittest.main()
