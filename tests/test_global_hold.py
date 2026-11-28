import asyncio
import os
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from security_final.hold import EEPGlobalSecurityHold

class GateTests(unittest.TestCase):
    def setUp(self):
        os.environ['EEP_FINAL_SECURITY_MODE']='lockdown'
        self.calls=[]
        async def downstream(scope, receive, send):
            self.calls.append(scope.get('path'))
            await send({'type':'http.response.start','status':200,'headers':[]})
            await send({'type':'http.response.body','body':b'ok'})
        self.app = EEPGlobalSecurityHold(downstream)
    def invoke(self, path, method):
        messages=[]
        async def send(m):messages.append(m)
        async def receive():return {'type':'http.request','body':b''}
        asyncio.run(self.app({'type':'http','path':path,'method':method,'headers':[]}, receive, send))
        return messages[0]['status']
    def test_api_get_held(self):self.assertEqual(self.invoke('/api/submissions','GET'),503)
    def test_non_api_get_held(self):self.assertEqual(self.invoke('/docs','GET'),503)
    def test_post_api_held(self):self.assertEqual(self.invoke('/api/dispatch/cases','POST'),403)
    def test_post_non_api_held(self):self.assertEqual(self.invoke('/auth/arcgis/callback','POST'),403)
    def test_delete_held(self):self.assertEqual(self.invoke('/assets/1','DELETE'),403)
    def test_no_downstream_requests(self):
        self.invoke('/api/submissions','GET')
        self.assertFalse(self.calls)
    def test_no_implicit_dev_mode(self):
        os.environ.pop('EEP_FINAL_SECURITY_MODE',None)
        with self.assertRaises(RuntimeError): EEPGlobalSecurityHold(None)
    def test_oidc_missing_config_fails(self):
        os.environ['EEP_FINAL_SECURITY_MODE']='oidc_readonly'
        for k in ('EEP_OIDC_ISSUER','EEP_OIDC_AUDIENCE','EEP_OIDC_JWKS_URL','EEP_ALLOWED_READ_ROLES'):
            os.environ.pop(k,None)
        with self.assertRaises(RuntimeError): EEPGlobalSecurityHold(None)
if __name__=='__main__':unittest.main()
