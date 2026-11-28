import asyncio
import os
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from production_ready.gate import EEPProductionGate

class SecurityTests(unittest.TestCase):
    def setUp(self):
        os.environ['EEP_SECURITY_MODE']='lockdown'
        self.hit=[]
        async def app(scope,receive,send):
            self.hit.append(scope['path'])
            await send({'type':'http.response.start','status':200,'headers':[]})
            await send({'type':'http.response.body','body':b'ok'})
        self.app=EEPProductionGate(app)

    def request(self,path,method='GET'):
        sent=[]
        async def recv():return {'type':'http.request','body':b'','more_body':False}
        async def send(msg):sent.append(msg)
        asyncio.run(self.app({'type':'http','path':path,'method':method,'headers':[]},recv,send))
        return sent[0]['status']

    def test_api_read_locked(self):self.assertEqual(self.request('/api/submissions'),503)
    def test_api_post_locked(self):self.assertEqual(self.request('/api/dispatch/cases','POST'),403)
    def test_api_delete_locked(self):self.assertEqual(self.request('/api/submissions/1','DELETE'),403)
    def test_non_api_passes(self):self.assertEqual(self.request('/docs'),200)
    def test_wrong_mode_refused(self):
        os.environ['EEP_SECURITY_MODE']='disabled'
        with self.assertRaises(RuntimeError):EEPProductionGate(lambda a,b,c:None)
    def test_missing_oidc_refused(self):
        os.environ['EEP_SECURITY_MODE']='oidc_readonly'
        for k in ['EEP_OIDC_ISSUER','EEP_OIDC_AUDIENCE','EEP_OIDC_JWKS_URL']:os.environ.pop(k,None)
        with self.assertRaises(RuntimeError):EEPProductionGate(lambda a,b,c:None)

if __name__=='__main__':unittest.main()
