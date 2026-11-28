"""Assignment endpoint for the isolated, disposable local preview only."""
import hmac
import sqlite3
import re
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from .assignment_prototype import assign_case
from .flows import _principal
from .http_prototype import COOKIE, RedactedAuthRoute, csrf_for_session
from .task_progress_prototype import record_progress


class AssignmentInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    case_id: UUID
    surveyor_id: UUID
    due_at: datetime


class ProgressInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    task_id: UUID
    action: Literal['ACKNOWLEDGE', 'START', 'SUBMIT', 'HOLD', 'RESUME', 'CANCEL']
    evidence: str = Field(default='', max_length=500)
    note: str = Field(default='', max_length=1200)


class SurveyorInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    display_name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=7, max_length=30)
    scope_id: UUID


def create_assignment_preview_router(auth: Path, sample: Path, origin: str) -> APIRouter:
    router = APIRouter(prefix='/api/preview', route_class=RedactedAuthRoute)

    def protected_token(request: Request):
        token = request.cookies.get(COOKIE, '')
        if request.headers.get('origin') != origin:
            raise HTTPException(403, 'Origin denied')
        if not token or len(token) > 200:
            raise HTTPException(401, 'Authentication required')
        if not hmac.compare_digest(request.headers.get('x-csrf-token', ''), csrf_for_session(token)):
            raise HTTPException(403, 'CSRF validation failed')
        return token

    @router.get('/surveyor-scopes')
    def surveyor_scopes(request: Request):
        token = request.cookies.get(COOKIE, '')
        if not token or len(token) > 200:
            raise HTTPException(401, 'Authentication required')
        try:
            with closing(sqlite3.connect(auth, timeout=15)) as db:
                principal = _principal(db, token)
                if not principal or principal[1] not in {'ADMIN', 'IT_SUPPORT'}:
                    raise HTTPException(401, 'Authentication required')
                if principal[1] == 'ADMIN':
                    rows = db.execute('SELECT id,kind,label FROM auth_scopes ORDER BY label,id LIMIT 100').fetchall()
                else:
                    rows = db.execute('''SELECT s.id,s.kind,s.label FROM auth_scopes s
                        JOIN auth_scope_grants g ON g.scope_id=s.id WHERE g.user_id=?
                        ORDER BY s.label,s.id LIMIT 100''', (principal[0],)).fetchall()
        except sqlite3.Error:
            raise HTTPException(503, 'Scope data unavailable') from None
        return {'items': [{'id': row[0], 'kind': row[1], 'label': row[2]} for row in rows]}

    @router.post('/surveyors', status_code=201)
    def create_surveyor(request: Request, payload: SurveyorInput):
        token = protected_token(request)
        name, phone, scope_id = payload.display_name.strip(), payload.phone.strip(), str(payload.scope_id)
        if not name or not re.fullmatch(r'\+?[0-9 ()-]{7,30}', phone) or sum(c.isdigit() for c in phone) < 7:
            raise HTTPException(422, 'Invalid name or phone number')
        try:
            with closing(sqlite3.connect(auth, timeout=15, uri=True)) as db, db:
                db.execute('ATTACH DATABASE ? AS sample', (sample.resolve().as_uri() + '?mode=rw',))
                db.execute('BEGIN IMMEDIATE')
                principal = _principal(db, token)
                if not principal or principal[1] not in {'ADMIN', 'IT_SUPPORT'}:
                    raise HTTPException(403, 'Registration not permitted')
                scope = db.execute('SELECT kind,label FROM auth_scopes WHERE id=?', (scope_id,)).fetchone()
                if not scope or (principal[1] == 'IT_SUPPORT' and not db.execute(
                    'SELECT 1 FROM auth_scope_grants WHERE user_id=? AND scope_id=?', (principal[0], scope_id)).fetchone()):
                    raise HTTPException(403, 'Registration not permitted')
                if 'phone' not in {row[1] for row in db.execute('PRAGMA sample.table_info(sems_dispatch_staff)')}:
                    raise HTTPException(409, 'Sample database does not support phone numbers')
                staff_id, now = str(uuid4()), datetime.now(timezone.utc).isoformat()
                db.execute('''INSERT INTO sample.sems_dispatch_staff
                    (staff_id,display_name,role,team,active,created_at,phone) VALUES (?,?,?,?,?,?,?)''',
                    (staff_id, name, 'SURVEYOR', scope[1] if scope[0] == 'TEAM' else '', 1, now, phone))
                db.execute('INSERT INTO auth_staff_scopes VALUES (?,?)', (staff_id, scope_id))
                db.execute('INSERT INTO auth_scope_audit VALUES (?,?,?,?,?,?)',
                    (str(uuid4()), principal[0], 'SAMPLE_SURVEYOR_REGISTERED', scope_id, staff_id, int(datetime.now(timezone.utc).timestamp())))
        except sqlite3.Error:
            raise HTTPException(503, 'Registration unavailable') from None
        return {'staff_id': staff_id, 'sample_only': True}

    @router.post('/assignments', status_code=201)
    def assign(request: Request, payload: AssignmentInput):
        token = protected_token(request)
        try:
            task = assign_case(auth, sample, token, str(payload.case_id), str(payload.surveyor_id), payload.due_at)
        except PermissionError:
            raise HTTPException(403, 'Assignment not permitted') from None
        except ValueError:
            raise HTTPException(409, 'Assignment cannot be made; check case, surveyor and deadline') from None
        except sqlite3.Error:
            raise HTTPException(503, 'Assignment unavailable') from None
        return {'task_id': task, 'status': 'ASSIGNED', 'sample_only': True}

    @router.post('/task-progress')
    def progress(request: Request, payload: ProgressInput):
        token = protected_token(request)
        try:
            status = record_progress(auth, sample, token, str(payload.task_id), payload.action, payload.evidence, payload.note)
        except PermissionError:
            raise HTTPException(403, 'Task update not permitted') from None
        except ValueError:
            raise HTTPException(409, 'Task update invalid; check status, reason and evidence') from None
        except sqlite3.Error:
            raise HTTPException(503, 'Task update unavailable') from None
        return {'status': status, 'sample_only': True}

    return router
