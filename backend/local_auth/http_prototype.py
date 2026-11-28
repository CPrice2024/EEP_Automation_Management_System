"""Isolated HTTP authentication prototype; do not mount in the operational app.

Requires HTTPS and an explicit trusted origin. This is not a complete or
production-reviewed access control system.
"""
import hashlib
import hmac
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field

from . import abuse, flows, policy

COOKIE = '__Host-eep_session'


def csrf_for_session(token: str) -> str:
    return hashlib.sha256(('eep-csrf-v1:' + token).encode('utf-8')).hexdigest()


class RedactedAuthRoute(APIRoute):
    """Prevent validation errors from reflecting credentials to the caller."""
    def get_route_handler(self):
        original = super().get_route_handler()

        async def handler(request: Request):
            try:
                response = await original(request)
            except RequestValidationError:
                return JSONResponse({'detail': 'Invalid request'}, status_code=422,
                                    headers={'Cache-Control': 'no-store'})
            except HTTPException as exc:
                return JSONResponse({'detail': exc.detail}, status_code=exc.status_code,
                                    headers={**(exc.headers or {}), 'Cache-Control': 'no-store'})
            response.headers['Cache-Control'] = 'no-store'
            return response
        return handler


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=1024)


class InviteRequest(BaseModel):
    username: str = Field(min_length=1, max_length=254)


class ActivationRequest(BaseModel):
    token: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=12, max_length=1024)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=12, max_length=1024)


class RecoveryCodeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=1024)


def create_auth_router(path: Path, trusted_origin: str, *, sample_no_account_limit: bool = False) -> APIRouter:
    """Build a router for an explicitly supplied, pre-initialized test store."""
    parsed = urlsplit(trusted_origin)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.path or parsed.query or parsed.fragment or parsed.username or parsed.password:
        raise ValueError('A single HTTPS origin is required')
    router = APIRouter(prefix='/auth/local', route_class=RedactedAuthRoute)

    def origin(request: Request):
        if request.headers.get('origin') != trusted_origin:
            raise HTTPException(403, 'Origin denied')

    def session(request: Request):
        token = request.cookies.get(COOKIE, '')
        if not token or len(token) > 200:
            raise HTTPException(401, 'Authentication required')
        with closing(sqlite3.connect(path, timeout=15)) as db:
            principal = flows._principal(db, token)
        if not principal:
            raise HTTPException(401, 'Authentication required')
        return token, principal

    def protected(request: Request):
        origin(request)
        token, principal = session(request)
        if not hmac.compare_digest(request.headers.get('x-csrf-token', ''), csrf_for_session(token)):
            raise HTTPException(403, 'CSRF validation failed')
        return token, principal

    def administrator(request: Request, action: str):
        _, principal = session(request)
        if not policy.allowed(principal[1], action):
            raise HTTPException(403, 'Administrator access required')
        return principal

    def limit_redemption(action: str, token: str):
        try:
            allowed = abuse.reserve_redemption(path, action, token)
        except sqlite3.Error:
            raise HTTPException(503, 'Security service unavailable') from None
        if not allowed:
            raise HTTPException(429, 'Try again later')

    @router.post('/login')
    def login(request: Request, response: Response, payload: Credentials):
        origin(request)
        try:
            token = flows.login(path, payload.username, payload.password, sample_no_account_limit=sample_no_account_limit)
        except ValueError:
            raise HTTPException(401, 'Invalid credentials or temporarily unavailable') from None
        response.headers['Cache-Control'] = 'no-store'
        response.set_cookie(COOKIE, token, max_age=3600, secure=True, httponly=True,
                            samesite='strict', path='/')
        return {'status': 'signed_in'}

    @router.get('/session')
    def current_session(request: Request, response: Response):
        token, principal = session(request)
        response.headers['Cache-Control'] = 'no-store'
        return {'user_id': principal[0], 'role': principal[1], 'csrf_token': csrf_for_session(token)}

    @router.get('/accounts')
    def accounts(request: Request, response: Response,
                 limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        administrator(request, 'accounts.read')
        with closing(sqlite3.connect(path, timeout=15)) as db:
            db.row_factory = sqlite3.Row
            total = db.execute('SELECT COUNT(*) FROM auth_users').fetchone()[0]
            rows = db.execute('''SELECT id,username,role,active,created_at FROM auth_users
                                 ORDER BY username COLLATE NOCASE,id LIMIT ? OFFSET ?''', (limit, offset)).fetchall()
        response.headers['Cache-Control'] = 'no-store'
        return {'total': total, 'limit': limit, 'offset': offset, 'items': [dict(row) for row in rows]}

    @router.get('/audit')
    def audit(request: Request, response: Response,
              limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        administrator(request, 'audit.read')
        with closing(sqlite3.connect(path, timeout=15)) as db:
            db.row_factory = sqlite3.Row
            # The prototype uses separate event tables. Return each stream
            # independently until a reviewed unified schema is available.
            security = db.execute('''SELECT id,actor_id,event_type,created_at FROM auth_security_events
                                     ORDER BY rowid DESC LIMIT ? OFFSET ?''', (limit, offset)).fetchall()
            targets = db.execute('''SELECT id,actor_id,target_id,event_type,created_at FROM auth_event_targets
                                    ORDER BY rowid DESC LIMIT ? OFFSET ?''', (limit, offset)).fetchall()
        response.headers['Cache-Control'] = 'no-store'
        return {'limit': limit, 'offset': offset, 'security_events': [dict(row) for row in security],
                'target_events': [dict(row) for row in targets]}

    @router.post('/logout')
    def logout(request: Request, response: Response):
        token, _ = protected(request)
        try:
            flows.logout(path, token)
        except PermissionError:
            raise HTTPException(401, 'Authentication required') from None
        response.delete_cookie(COOKIE, path='/', secure=True, httponly=True, samesite='strict')
        response.headers['Cache-Control'] = 'no-store'
        return {'status': 'signed_out'}

    @router.post('/invitations', status_code=201)
    def invite(request: Request, response: Response, payload: InviteRequest):
        token, _ = protected(request)
        try:
            user_id, invitation = flows.create_invitation(path, token, payload.username)
        except PermissionError:
            raise HTTPException(403, 'Administrator access required') from None
        except (ValueError, sqlite3.IntegrityError):
            raise HTTPException(409, 'Account could not be created') from None
        response.headers['Cache-Control'] = 'no-store'
        return {'user_id': user_id, 'invitation_token': invitation}

    @router.post('/change-password')
    def change_password(request: Request, response: Response, payload: PasswordChangeRequest):
        token, _ = protected(request)
        try:
            flows.change_password(path, token, payload.current_password, payload.new_password)
        except (PermissionError, ValueError):
            raise HTTPException(400, 'Password change failed') from None
        response.delete_cookie(COOKIE, path='/', secure=True, httponly=True, samesite='strict')
        response.headers['Cache-Control'] = 'no-store'
        return {'status': 'password_updated_sign_in_again'}

    @router.post('/activate')
    def activate(request: Request, response: Response, payload: ActivationRequest):
        origin(request)
        limit_redemption('activate', payload.token)
        try:
            flows.accept_invitation(path, payload.token, payload.password)
        except ValueError:
            raise HTTPException(400, 'Invalid or expired invitation') from None
        response.headers['Cache-Control'] = 'no-store'
        return {'status': 'activated'}

    @router.post('/admin-recovery-code')
    def issue_admin_recovery(request: Request, response: Response, payload: RecoveryCodeRequest):
        token, _ = protected(request)
        try:
            recovery, expires_at = flows.issue_admin_recovery(path, token, payload.current_password)
        except PermissionError:
            raise HTTPException(403, 'Administrator access required') from None
        except ValueError:
            raise HTTPException(400, 'Recovery code request failed') from None
        response.headers['Cache-Control'] = 'no-store'
        return {'recovery_code': recovery, 'expires_at': expires_at}

    @router.post('/recover-admin')
    def recover_admin(request: Request, response: Response, payload: ActivationRequest):
        origin(request)
        limit_redemption('admin_recovery', payload.token)
        try:
            flows.redeem_admin_recovery(path, payload.token, payload.password)
        except ValueError:
            raise HTTPException(400, 'Invalid or expired recovery code') from None
        response.headers['Cache-Control'] = 'no-store'
        return {'status': 'password_updated'}

    @router.post('/accounts/{user_id}/reset')
    def issue_reset(user_id: str, request: Request, response: Response):
        token, _ = protected(request)
        try:
            reset = flows.issue_support_reset(path, token, user_id)
        except PermissionError:
            raise HTTPException(403, 'Administrator access required') from None
        except ValueError:
            raise HTTPException(404, 'Active IT support account not found') from None
        response.headers['Cache-Control'] = 'no-store'
        return {'reset_token': reset}

    @router.post('/reset')
    def reset_password(request: Request, response: Response, payload: ActivationRequest):
        origin(request)
        limit_redemption('reset', payload.token)
        try:
            flows.accept_support_reset(path, payload.token, payload.password)
        except ValueError:
            raise HTTPException(400, 'Invalid or expired reset') from None
        response.headers['Cache-Control'] = 'no-store'
        return {'status': 'password_updated'}

    @router.post('/accounts/{user_id}/deactivate')
    def deactivate(user_id: str, request: Request, response: Response):
        token, _ = protected(request)
        try:
            flows.deactivate_support(path, token, user_id)
        except PermissionError:
            raise HTTPException(403, 'Administrator access required') from None
        except ValueError:
            raise HTTPException(404, 'IT support account not found') from None
        response.headers['Cache-Control'] = 'no-store'
        return {'status': 'deactivated'}

    @router.post('/accounts/{user_id}/reinvite')
    def reinvite(user_id: str, request: Request, response: Response):
        token, _ = protected(request)
        try:
            invitation = flows.reissue_support_invitation(path, token, user_id)
        except PermissionError:
            raise HTTPException(403, 'Administrator access required') from None
        except ValueError:
            raise HTTPException(404, 'Inactive IT support account not found') from None
        response.headers['Cache-Control'] = 'no-store'
        return {'invitation_token': invitation}

    return router
