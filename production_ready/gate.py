"""Fail-closed ASGI gate for EEP-SEMS.

Security policy:
- Enforce all /api/* paths in strict mode; no anonymous reads.
- OIDC JWT must pass cryptographic validation against configured issuer JWKS.
- Read-only until object-level authorization and audit controls exist.
- Do NOT expose localhost dev server to an untrusted network.
Requires: pip install PyJWT[crypto]>=2.10,<3
"""
import json
import os
import re


def _env(name):
    return os.environ.get(name, '').strip()


def _is_endpoint(path):
    return path.startswith('/api/') or path == '/api'


class EEPProductionGate:
    def __init__(self, app):
        self.app = app
        self.mode = _env('EEP_SECURITY_MODE').lower()
        if self.mode not in ('lockdown', 'oidc_readonly'):
            raise RuntimeError('Set EEP_SECURITY_MODE=lockdown or oidc_readonly (no implicit permissive mode)')
        if self.mode == 'oidc_readonly':
            self.issuer = _env('EEP_OIDC_ISSUER')
            self.audience = _env('EEP_OIDC_AUDIENCE')
            self.jwks_url = _env('EEP_OIDC_JWKS_URL')
            self.role_claim = _env('EEP_OIDC_ROLE_CLAIM') or 'roles'
            if not all([self.issuer,self.audience,self.jwks_url]):
                raise RuntimeError('OIDC issuer, audience and JWKS URL are required')
            if not self.issuer.startswith('https://') or not self.jwks_url.startswith('https://'):
                raise RuntimeError('OIDC issuer and JWKS URLs must use HTTPS')
            # Explicit allowlist of read roles, set only after provider-claim mapping is verified
            roles = _env('EEP_ALLOWED_READ_ROLES')
            if not roles:
                raise RuntimeError('EEP_ALLOWED_READ_ROLES required for OIDC read-only mode')
            self.allowed_roles = set(v.strip() for v in roles.split(',') if v.strip())
            if not self.allowed_roles:
                raise RuntimeError('No allowed roles configured')
            try:
                import jwt
                from jwt import PyJWKClient
            except ImportError as exc:
                raise RuntimeError('Install PyJWT[crypto] for OIDC mode') from exc
            self.jwt = jwt
            self.jwk = PyJWKClient(self.jwks_url)

    @staticmethod
    async def _deny(send, status, code):
        payload=json.dumps({'detail':code}).encode('utf-8')
        await send({'type':'http.response.start','status':status,'headers':[(b'content-type',b'application/json'),(b'cache-control',b'no-store')]})
        await send({'type':'http.response.body','body':payload})

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            # WebSockets fail closed: don't bypass authentication by upgrading
            if scope['type'] == 'websocket':
                await send({'type':'websocket.close','code':1008})
                return
            return await self.app(scope,receive,send)
        path = scope.get('path','')
        method = scope.get('method','GET').upper()
        # Deny API changes even when non-API alias is used? This guards only /api/*;
        # review all other routes before deployment.
        if not _is_endpoint(path):
            return await self.app(scope,receive,send)
        if method not in ('GET','HEAD'):
            return await self._deny(send,403,'PRODUCTION_WRITE_HOLD')
        if self.mode == 'lockdown':
            return await self._deny(send,503,'PRODUCTION_API_LOCKED')
        headers={k.lower():v for k,v in scope.get('headers',[])}
        auth=headers.get(b'authorization',b'').decode('latin1')
        if not auth.startswith('Bearer ') or not auth[7:].strip():
            return await self._deny(send,401,'AUTH_REQUIRED')
        try:
            token=auth[7:].strip()
            key=self.jwk.get_signing_key_from_jwt(token).key
            claims=self.jwt.decode(token,key,algorithms=['RS256'],issuer=self.issuer,audience=self.audience,options={'require':['exp','iat','iss','aud','sub']},leeway=30)
            raw=claims.get(self.role_claim,[])
            roles=set(raw if isinstance(raw,list) else [raw])
            if not roles.intersection(self.allowed_roles):
                return await self._deny(send,403,'ROLE_NOT_AUTHORIZED')
            scope.setdefault('state',{})['eep_principal']={'subject':claims['sub'],'roles':sorted(roles)}
        except Exception:
            return await self._deny(send,401,'INVALID_AUTH_TOKEN')
        return await self.app(scope,receive,send)
