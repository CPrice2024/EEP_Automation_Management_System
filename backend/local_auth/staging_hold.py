"""Test-only Stage 2 boundary; not registered on the operational application.

This holds operational HTTP routes except the explicitly scoped case-read
prototype. It cannot by itself prevent import-time, lifespan or background
side effects, and is not a deployment solution.
"""
import json
import re

_AUTH_ROUTES = frozenset({
    ('POST', '/auth/local/login'), ('GET', '/auth/local/session'),
    ('GET', '/auth/local/accounts'), ('GET', '/auth/local/audit'),
    ('POST', '/auth/local/logout'), ('POST', '/auth/local/invitations'),
    ('POST', '/auth/local/change-password'), ('POST', '/auth/local/activate'),
    ('POST', '/auth/local/admin-recovery-code'), ('POST', '/auth/local/recover-admin'),
    ('POST', '/auth/local/reset'),
    # This staging-only endpoint performs its own session and scope checks.
    ('GET', '/api/secure-dispatch/cases'),
    ('GET', '/api/secure-dispatch/scopes'), ('POST', '/api/secure-dispatch/scopes'),
    ('GET', '/api/secure-dispatch/scope-audit'),
    ('GET', '/api/secure-dispatch/surveyors'),
    ('GET', '/api/secure-dispatch/assets'),
    ('GET', '/api/secure-dispatch/asset-relationships'),
    ('GET', '/api/secure-dispatch/tasks'),
})
_ACCOUNT_ACTION = re.compile(r'^/auth/local/accounts/[0-9a-fA-F-]{36}/(?:reset|deactivate|reinvite)$')
_SCOPE_ACTION = re.compile(r'^/api/secure-dispatch/scopes/[0-9a-fA-F-]{36}/(?:grants|cases|surveyors)/[0-9a-fA-F-]{36}$')
_CASE_EVENTS = re.compile(r'^/api/secure-dispatch/cases/[0-9a-fA-F-]{36}/events$')
_SCOPE_LIST = re.compile(r'^/api/secure-dispatch/scopes/[0-9a-fA-F-]{36}/(?:grants|cases|surveyors)$')
_REFERENCE_REVIEW = re.compile(r'^/api/secure-dispatch/reference-review/(?:transmission_line|reference_qc|reconciliation)$')


class StagingOperationalHold:
    def __init__(self, app):
        self.app = app

    @staticmethod
    async def _reject(send, status, detail):
        body = json.dumps({'detail': detail}).encode('utf-8')
        await send({'type': 'http.response.start', 'status': status,
                    'headers': [(b'content-type', b'application/json'),
                                (b'cache-control', b'no-store'),
                                (b'content-length', str(len(body)).encode())]})
        await send({'type': 'http.response.body', 'body': body})

    async def __call__(self, scope, receive, send):
        if scope['type'] == 'websocket':
            await send({'type': 'websocket.close', 'code': 1008})
            return
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        method, path = scope.get('method', '').upper(), scope.get('path', '')
        allowed = ((method, path) in _AUTH_ROUTES
                   or (method == 'POST' and bool(_ACCOUNT_ACTION.fullmatch(path)))
                   or (method == 'GET' and bool(_CASE_EVENTS.fullmatch(path)))
                   or (method == 'GET' and bool(_SCOPE_LIST.fullmatch(path)))
                   or (method == 'GET' and bool(_REFERENCE_REVIEW.fullmatch(path)))
                   or (method in {'POST', 'DELETE'} and bool(_SCOPE_ACTION.fullmatch(path))))
        if scope.get('root_path', '') or not allowed:
            return await self._reject(send, 423, 'OPERATIONAL_ACCESS_HELD')
        if scope.get('scheme') != 'https':
            return await self._reject(send, 400, 'HTTPS_REQUIRED')
        return await self.app(scope, receive, send)
