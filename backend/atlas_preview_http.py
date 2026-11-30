"""Isolated Atlas HTTP prototype. Not mounted by the operational application.

The caller owns the supplied client and test database. This prototype has no
data migration, admin bootstrap, deployment configuration or operational writes.
"""
import hmac
import re
from datetime import datetime
from typing import Literal
from uuid import UUID
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError, PyMongoError
from starlette.middleware.trustedhost import TrustedHostMiddleware

import atlas_mvp_cases
import atlas_mvp_accounts
import atlas_mvp_assets
import atlas_mvp_dispatch
import atlas_mvp_account_lifecycle
import atlas_mvp_admin_recovery
import atlas_mvp_invitations
import atlas_mvp_relationships
import atlas_mvp_reference_review
import atlas_mvp_scope_admin
import atlas_mvp_survey_reconciliation
import atlas_mvp_sessions
import atlas_mvp_surveyors
import atlas_mvp_tasks
from local_auth.http_prototype import COOKIE, RedactedAuthRoute, csrf_for_session


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=1024)


class NewSupportAccount(BaseModel):
    username: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=6, max_length=1024)


class NewScope(BaseModel):
    kind: str = Field(min_length=1, max_length=20)
    label: str = Field(min_length=1, max_length=120)


class InvitationRequest(BaseModel):
    username: str = Field(min_length=1, max_length=254)


class ActivateRequest(BaseModel):
    token: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=6, max_length=1024)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=6, max_length=1024)


class RecoveryRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=1024)


class SurveyorInput(BaseModel):
    display_name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=7, max_length=30)
    scope_id: UUID


class SurveyReferenceInput(BaseModel):
    submission_id: str = Field(min_length=1, max_length=100)
    reference_id: str = Field(min_length=1, max_length=100)


class AssignmentInput(BaseModel):
    case_id: UUID
    surveyor_id: UUID
    due_at: datetime


class ProgressInput(BaseModel):
    task_id: UUID
    action: Literal['ACKNOWLEDGE', 'START', 'SUBMIT', 'HOLD', 'RESUME', 'CANCEL']
    evidence: str = Field(default='', max_length=500)
    note: str = Field(default='', max_length=1200)


def create_atlas_test_app(client, database, *, origin: str, sample_no_account_limit=False, sample_dispatch=False):
    """Create an HTTPS loopback-only API for explicitly supplied test storage."""
    parsed = urlsplit(origin)
    try:
        port = parsed.port
    except ValueError:
        raise ValueError('Atlas test service requires a local HTTPS origin') from None
    if (parsed.scheme != 'https' or parsed.hostname != '127.0.0.1' or port is None or
            parsed.netloc != f'127.0.0.1:{port}' or parsed.path or parsed.query or parsed.fragment):
        raise ValueError('Atlas test service requires the local HTTPS preview origin')
    return _create_atlas_app(client, database, origin=origin, allowed_host='127.0.0.1',
                             sample_no_account_limit=sample_no_account_limit, sample_dispatch=sample_dispatch)


def create_atlas_hosted_app(client, database, *, origin: str, service_host: str, proxy_secret: str):
    """Create a restricted hosted MVP API for a single Vercel origin and Render host."""
    parsed = urlsplit(origin)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.netloc != parsed.hostname
            or parsed.path or parsed.query or parsed.fragment
            or not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.vercel\.app', parsed.hostname)):
        raise ValueError('A single HTTPS Vercel origin is required')
    if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.onrender\.com', service_host or ''):
        raise ValueError('A single Render service host is required')
    if not re.fullmatch(r'[a-f0-9]{64}', proxy_secret or ''):
        raise ValueError('A 64-character hexadecimal proxy secret is required')
    return _create_atlas_app(client, database, origin=origin, allowed_host=service_host,
                             sample_no_account_limit=False, sample_dispatch=False, proxy_secret=proxy_secret)


def _create_atlas_app(client, database, *, origin, allowed_host, sample_no_account_limit, sample_dispatch, proxy_secret=None):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.router.route_class = RedactedAuthRoute
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[allowed_host])

    @app.middleware('http')
    async def restrict_transport(request: Request, call_next):
        if request.scope.get('root_path', ''):
            return Response(status_code=400, headers={'Cache-Control': 'no-store'})
        if proxy_secret is not None:
            supplied = request.headers.get('x-eep-proxy-secret', '')
            if not re.fullmatch(r'[a-f0-9]{64}', supplied) or not hmac.compare_digest(supplied, proxy_secret):
                return Response(status_code=403, headers={'Cache-Control': 'no-store'})
        elif request.scope.get('scheme') != 'https':
            return Response(status_code=400, headers={'Cache-Control': 'no-store'})
        return await call_next(request)

    def token_for(request: Request):
        token = request.cookies.get(COOKIE, '')
        if not token or len(token) > 200:
            raise HTTPException(401, 'Authentication required')
        return token

    def verify_origin(request: Request):
        if request.headers.get('origin') != origin:
            raise HTTPException(403, 'Origin denied')

    def protected_token(request: Request):
        verify_origin(request)
        token = token_for(request)
        if not hmac.compare_digest(request.headers.get('x-csrf-token', ''), csrf_for_session(token)):
            raise HTTPException(403, 'CSRF validation failed')
        return token

    def admin_action(action):
        try:
            return action()
        except PermissionError:
            raise HTTPException(403, 'Administrator access required') from None
        except DuplicateKeyError:
            raise HTTPException(409, 'Account or scope link already exists') from None
        except ValueError:
            raise HTTPException(400, 'Invalid account or scope details') from None
        except PyMongoError:
            raise HTTPException(503, 'Administration service unavailable') from None

    @app.post('/auth/local/login')
    def login(request: Request, response: Response, payload: Credentials):
        verify_origin(request)
        try:
            token = atlas_mvp_sessions.login(client, database, payload.username, payload.password,
                                             sample_no_account_limit=sample_no_account_limit)
        except ValueError:
            raise HTTPException(401, 'Invalid credentials or temporarily unavailable') from None
        except PyMongoError:
            raise HTTPException(503, 'Authentication service unavailable') from None
        response.set_cookie(COOKIE, token, max_age=3600, secure=True, httponly=True,
                            samesite='strict', path='/')
        return {'status': 'signed_in'}

    @app.get('/auth/local/session')
    def session(request: Request):
        token = token_for(request)
        try:
            principal = atlas_mvp_sessions.principal(database, token)
        except PyMongoError:
            raise HTTPException(503, 'Authentication service unavailable') from None
        if not principal:
            raise HTTPException(401, 'Authentication required')
        return {'user_id': principal[0], 'role': principal[1], 'csrf_token': csrf_for_session(token)}

    @app.post('/auth/local/logout')
    def logout(request: Request, response: Response):
        verify_origin(request)
        token = token_for(request)
        if not hmac.compare_digest(request.headers.get('x-csrf-token', ''), csrf_for_session(token)):
            raise HTTPException(403, 'CSRF validation failed')
        try:
            atlas_mvp_sessions.logout(database, token)
        except PyMongoError:
            raise HTTPException(503, 'Authentication service unavailable') from None
        response.delete_cookie(COOKIE, path='/', secure=True, httponly=True, samesite='strict')
        return {'status': 'signed_out'}

    def scoped_list(request: Request, reader, limit, offset):
        token = token_for(request)
        try:
            return reader(client, database, token, limit=limit, offset=offset)
        except PermissionError as error:
            if str(error) == 'No operating scope assigned':
                raise HTTPException(403, 'No operating scope assigned') from None
            raise HTTPException(401, 'Authentication required') from None
        except PyMongoError:
            raise HTTPException(503, 'Scoped data unavailable') from None

    @app.get('/api/secure-dispatch/cases')
    def cases(request: Request, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
              category: Literal['DESK_REVIEW', 'FIELD_REVISIT', 'REFERENCE_REVIEW'] | None = None):
        if category is None:
            return scoped_list(request, atlas_mvp_cases.list_cases, limit, offset)
        return scoped_list(request, lambda c, d, t, **kw: atlas_mvp_cases.list_cases(c, d, t, category=category, **kw), limit, offset)

    @app.get('/api/secure-dispatch/surveyors')
    def surveyors(request: Request, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        return scoped_list(request, atlas_mvp_surveyors.list_surveyors, limit, offset)

    @app.get('/api/secure-dispatch/cases/{case_id}/events')
    def case_events(request: Request, case_id: str, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
        token = token_for(request)
        try:
            return atlas_mvp_cases.list_case_events(client, database, token, case_id, limit=limit, offset=offset)
        except PermissionError as error:
            if str(error) == 'No operating scope assigned':
                raise HTTPException(403, 'No operating scope assigned') from None
            raise HTTPException(401, 'Authentication required') from None
        except ValueError:
            raise HTTPException(404, 'Case not found') from None
        except PyMongoError:
            raise HTTPException(503, 'Scoped data unavailable') from None

    @app.get('/api/secure-dispatch/assets')
    def assets(request: Request, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
               status: Literal['PASSED', 'REVIEW_REQUIRED'] | None = None,
               asset_type: Literal['substation', 'tower'] | None = None):
        token = token_for(request)
        try:
            return atlas_mvp_assets.list_assets(client, database, token, limit=limit, offset=offset, status=status, asset_type=asset_type)
        except PermissionError as error:
            if str(error) == 'No operating scope assigned':
                raise HTTPException(403, 'No operating scope assigned') from None
            raise HTTPException(401, 'Authentication required') from None
        except PyMongoError:
            raise HTTPException(503, 'Scoped data unavailable') from None

    @app.get('/api/secure-dispatch/asset-relationships')
    def asset_relationships(request: Request, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        return scoped_list(request, atlas_mvp_relationships.list_relationships, limit, offset)

    @app.get('/api/secure-dispatch/survey-reconciliation')
    def survey_reconciliation(request: Request, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
        token = token_for(request)
        return admin_action(lambda: atlas_mvp_survey_reconciliation.list_submissions(client, database, token, limit=limit, offset=offset))

    @app.post('/api/secure-dispatch/survey-reconciliation')
    def confirm_survey_reference(request: Request, payload: SurveyReferenceInput):
        token = protected_token(request)
        relationship_id = admin_action(lambda: atlas_mvp_survey_reconciliation.link_submission(
            client, database, token, payload.submission_id, payload.reference_id))
        return {'relationship_id': relationship_id}

    @app.get('/api/secure-dispatch/reference-review/{kind}')
    def reference_review(request: Request, kind: Literal['transmission_line', 'reference_qc', 'reconciliation'],
                         limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        return scoped_list(request, lambda c, d, t, **kw: atlas_mvp_reference_review.list_records(c, d, t, kind=kind, **kw), limit, offset)

    @app.get('/api/secure-dispatch/tasks')
    def tasks(request: Request, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
              surveyor_id: str | None = Query(None, min_length=1, max_length=100),
              status: Literal['ASSIGNED', 'ACKNOWLEDGED', 'IN_PROGRESS', 'SUBMITTED_FOR_VERIFICATION',
                              'REWORK_REQUIRED', 'DEMO_VERIFIED_CLOSED', 'ON_HOLD', 'CANCELLED'] | None = None,
              q: str | None = Query(None, max_length=100), overdue: bool = False):
        token = token_for(request)
        try:
            return atlas_mvp_tasks.list_tasks(client, database, token, limit=limit, offset=offset,
                surveyor_id=surveyor_id, status=status, q=q, overdue=overdue)
        except PermissionError as error:
            if str(error) == 'No operating scope assigned':
                raise HTTPException(403, 'No operating scope assigned') from None
            raise HTTPException(401, 'Authentication required') from None
        except PyMongoError:
            raise HTTPException(503, 'Scoped data unavailable') from None

    @app.get('/auth/local/accounts')
    def accounts(request: Request, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        token = token_for(request)
        return admin_action(lambda: atlas_mvp_scope_admin.list_admin_records(
            client, database, token, 'accounts', limit=limit, offset=offset))

    @app.post('/auth/local/test-accounts', status_code=201)
    def create_account(request: Request, payload: NewSupportAccount):
        token = protected_token(request)
        user_id = admin_action(lambda: atlas_mvp_accounts.create_support_account(
            client, database, token, payload.username, payload.password))
        return {'id': user_id}

    @app.post('/auth/local/invitations', status_code=201)
    def invite(request: Request, payload: InvitationRequest):
        token = protected_token(request)
        user_id, invitation = admin_action(lambda: atlas_mvp_invitations.create_invitation(
            client, database, token, payload.username))
        return {'user_id': user_id, 'invitation_token': invitation}

    @app.post('/auth/local/activate')
    def activate(request: Request, payload: ActivateRequest):
        verify_origin(request)
        try:
            atlas_mvp_invitations.accept_invitation(client, database, payload.token, payload.password)
        except ValueError:
            raise HTTPException(400, 'Invalid or expired invitation') from None
        except PyMongoError:
            raise HTTPException(503, 'Authentication service unavailable') from None
        return {'status': 'activated'}

    @app.post('/auth/local/accounts/{user_id}/{action}')
    def manage_account(request: Request, user_id: str, action: str):
        token = protected_token(request)
        if action not in ('deactivate', 'reinvite', 'reset'):
            raise HTTPException(404, 'Not found')
        issued = admin_action(lambda: atlas_mvp_account_lifecycle.manage_support(
            client, database, token, user_id, action))
        if action == 'reinvite':
            return {'invitation_token': issued}
        if action == 'reset':
            return {'reset_token': issued}
        return {'status': 'deactivated'}

    @app.post('/auth/local/reset')
    def reset(request: Request, payload: ActivateRequest):
        verify_origin(request)
        try:
            atlas_mvp_account_lifecycle.accept_reset(client, database, payload.token, payload.password)
        except ValueError:
            raise HTTPException(400, 'Invalid or expired reset') from None
        except PyMongoError:
            raise HTTPException(503, 'Authentication service unavailable') from None
        return {'status': 'password_updated'}

    @app.post('/auth/local/change-password')
    def change_password(request: Request, response: Response, payload: ChangePasswordRequest):
        token = protected_token(request)
        try:
            atlas_mvp_accounts.change_password(client, database, token, payload.current_password, payload.new_password)
        except (PermissionError, ValueError):
            raise HTTPException(400, 'Password change failed') from None
        except PyMongoError:
            raise HTTPException(503, 'Authentication service unavailable') from None
        response.delete_cookie(COOKIE, path='/', secure=True, httponly=True, samesite='strict')
        return {'status': 'password_updated_sign_in_again'}

    @app.post('/auth/local/admin-recovery-code')
    def issue_recovery(request: Request, payload: RecoveryRequest):
        token = protected_token(request)
        try:
            code, expires = atlas_mvp_admin_recovery.issue_recovery(client, database, token, payload.current_password)
        except PermissionError:
            raise HTTPException(403, 'Administrator access required') from None
        except ValueError:
            raise HTTPException(400, 'Recovery code request failed') from None
        except PyMongoError:
            raise HTTPException(503, 'Authentication service unavailable') from None
        return {'recovery_code': code, 'expires_at': expires}

    @app.post('/auth/local/recover-admin')
    def recover_admin(request: Request, payload: ActivateRequest):
        verify_origin(request)
        try:
            atlas_mvp_admin_recovery.redeem_recovery(client, database, payload.token, payload.password)
        except ValueError:
            raise HTTPException(400, 'Invalid or expired recovery code') from None
        except PyMongoError:
            raise HTTPException(503, 'Authentication service unavailable') from None
        return {'status': 'password_updated'}

    @app.get('/api/secure-dispatch/scopes')
    def scopes(request: Request, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        token = token_for(request)
        return admin_action(lambda: atlas_mvp_scope_admin.list_admin_records(
            client, database, token, 'scopes', limit=limit, offset=offset))

    @app.get('/api/secure-dispatch/scope-audit')
    def scope_audit(request: Request, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
        token = token_for(request)
        return admin_action(lambda: atlas_mvp_scope_admin.list_scope_audit(
            client, database, token, limit=limit, offset=offset))

    @app.post('/api/secure-dispatch/scopes', status_code=201)
    def add_scope(request: Request, payload: NewScope):
        token = protected_token(request)
        scope_id = admin_action(lambda: atlas_mvp_scope_admin.create_scope(
            client, database, token, payload.kind, payload.label))
        return {'id': scope_id}

    @app.post('/api/secure-dispatch/scopes/{scope_id}/{resource}/{subject_id}')
    def add_mapping(request: Request, scope_id: str, resource: str, subject_id: str):
        token = protected_token(request)
        admin_action(lambda: atlas_mvp_scope_admin.change_mapping(
            client, database, token, scope_id, resource, subject_id))
        return {'status': 'assigned'}

    @app.delete('/api/secure-dispatch/scopes/{scope_id}/{resource}/{subject_id}')
    def remove_mapping(request: Request, scope_id: str, resource: str, subject_id: str):
        token = protected_token(request)
        admin_action(lambda: atlas_mvp_scope_admin.change_mapping(
            client, database, token, scope_id, resource, subject_id, remove=True))
        return {'status': 'removed'}

    if sample_dispatch:
        @app.get('/api/preview/assignment-status')
        def assignment_status():
            return {'sample_only': True, 'persistent': True}

        def sample_action(action):
            try:
                return action()
            except PermissionError:
                raise HTTPException(403, 'Sample action not permitted') from None
            except ValueError:
                raise HTTPException(409, 'Sample action could not be completed') from None
            except PyMongoError:
                raise HTTPException(503, 'Sample service unavailable') from None

        @app.get('/api/preview/surveyor-scopes')
        def surveyor_scopes(request: Request):
            token = token_for(request)
            return sample_action(lambda: atlas_mvp_dispatch.list_surveyor_scopes(client, database, token))

        @app.post('/api/preview/surveyors', status_code=201)
        def register_surveyor(request: Request, payload: SurveyorInput):
            token = protected_token(request)
            staff_id = sample_action(lambda: atlas_mvp_dispatch.register_surveyor(
                client, database, token, payload.display_name, payload.phone, str(payload.scope_id)))
            return {'staff_id': staff_id, 'sample_only': True}

        @app.post('/api/preview/assignments', status_code=201)
        def assign(request: Request, payload: AssignmentInput):
            token = protected_token(request)
            task_id = sample_action(lambda: atlas_mvp_dispatch.assign_case(
                client, database, token, str(payload.case_id), str(payload.surveyor_id), payload.due_at))
            return {'task_id': task_id, 'status': 'ASSIGNED', 'sample_only': True}

        @app.post('/api/preview/task-progress')
        def progress(request: Request, payload: ProgressInput):
            token = protected_token(request)
            status = sample_action(lambda: atlas_mvp_dispatch.record_progress(
                client, database, token, str(payload.task_id), payload.action, payload.evidence, payload.note))
            return {'status': status, 'sample_only': True}

    return app
