"""EEP-SEMS global ASGI write hold and optionally verified read access.

NOT a full authorization solution. All mutating endpoints remain blocked.
Install only after reviewing route inventory. This protects non-/api paths too.
"""
import json
import os

SAFE_METHODS = frozenset({'GET', 'HEAD'})

class EEPGlobalSecurityHold:
    def __init__(self, app):
        self.app = app
        self.mode = os.environ.get('EEP_FINAL_SECURITY_MODE', '').strip().lower()
        if self.mode not in ('lockdown', 'oidc_readonly'):
            raise RuntimeError('Set EEP_FINAL_SECURITY_MODE=lockdown or oidc_readonly; no permissive fallback')
        if self.mode == 'oidc_readonly':
            self.issuer = os.environ.get('EEP_OIDC_ISSUER', '').strip()
            self.audience = os.environ.get('EEP_OIDC_AUDIENCE', '').strip()
            self.jwks_url = os.environ.get('EEP_OIDC_JWKS_URL', '').strip()
            roles = os.environ.get('EEP_ALLOWED_READ_ROLES', '').strip()
            self.claim = os.environ.get('EEP_OIDC_ROLE_CLAIM', 'roles').strip()
            if not all((self.issuer, self.audience, self.jwks_url, roles)):
                raise RuntimeError('OIDC issuer, audience, JWKS URL and read role allowlist required')
            if not self.issuer.startswith('https://') or not self.jwks_url.startswith('https://'):
                raise RuntimeError('Issuer/JWKS URLs must be HTTPS')
            self.roles = set(filter(None, (s.strip() for s in roles.split(','))))
            if not self.roles: raise RuntimeError('Empty read role allowlist')
            try:
                import jwt
                from jwt import PyJWKClient
            except ImportError as exc:
                raise RuntimeError('Install PyJWT[crypto] for verified OIDC mode') from exc
            self.jwt = jwt
            self.jwks = PyJWKClient(self.jwks_url)

    @staticmethod
    async def _reject(send, status, detail):
        data = json.dumps({'detail': detail}).encode('utf-8')
        await send({'type':'http.response.start','status':status,'headers':[(b'content-type',b'application/json'),(b'cache-control',b'no-store'),(b'content-length',str(len(data)).encode())]})
        await send({'type':'http.response.body','body':data})

    async def __call__(self, scope, receive, send):
        if scope['type'] == 'websocket':
            await send({'type':'websocket.close','code':1008})
            return
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        method = scope.get('method', 'GET').upper()
        # No exceptions for login callbacks, docs, or health on protected app.
        # Deploy dedicated health endpoint on a separate app/port if needed.
        if method not in SAFE_METHODS:
            return await self._reject(send, 403, 'ALL_WRITES_HELD_PENDING_AUTHORIZATION')
        if self.mode == 'lockdown':
            return await self._reject(send, 503, 'APP_LOCKED_FOR_SECURITY_REVIEW')
        h = dict((k.lower(), v) for k,v in scope.get('headers',[]))
        bearer = h.get(b'authorization', b'').decode('latin1')
        if not bearer.startswith('Bearer ') or not bearer[7:].strip():
            return await self._reject(send, 401, 'AUTH_REQUIRED')
        try:
            token = bearer[7:].strip()
            signing_key = self.jwks.get_signing_key_from_jwt(token).key
            claims = self.jwt.decode(token, signing_key, algorithms=['RS256'], issuer=self.issuer,
                                     audience=self.audience, leeway=30,
                                     options={'require': ['sub','exp','iat','iss','aud']})
        except Exception:
            return await self._reject(send, 401, 'INVALID_TOKEN')
        raw = claims.get(self.claim, [])
        provided = set(raw if isinstance(raw, list) else [raw]) if isinstance(raw, (list, str)) else set()
        if not provided.intersection(self.roles):
            return await self._reject(send, 403, 'ROLE_DENIED')
        scope.setdefault('state', {})['eep_principal'] = {'subject': claims['sub'], 'roles': sorted(provided)}
        return await self.app(scope, receive, send)
