"""Isolated scope prototype. Not registered on the operational application.

Scope IDs and case links are explicitly created by a verified administrator;
no permissions are inferred from unverified names or client-supplied actors.
This test-only schema is not a migration.
"""
import sqlite3
import hmac
import time
import uuid
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field

from .flows import _principal
from .http_prototype import COOKIE, RedactedAuthRoute, csrf_for_session


def _ro(path: Path) -> str:
    return path.resolve().as_uri() + '?mode=ro'


def initialize_test_scopes(path: Path):
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS auth_scopes (
            id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('TEAM','REGION')),
            label TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS auth_scope_grants (
            user_id TEXT NOT NULL, scope_id TEXT NOT NULL,
            PRIMARY KEY(user_id,scope_id),
            FOREIGN KEY(user_id) REFERENCES auth_users(id),
            FOREIGN KEY(scope_id) REFERENCES auth_scopes(id)
        );
        CREATE TABLE IF NOT EXISTS auth_case_scopes (
            case_id TEXT NOT NULL, scope_id TEXT NOT NULL,
            PRIMARY KEY(case_id,scope_id),
            FOREIGN KEY(scope_id) REFERENCES auth_scopes(id)
        );
        CREATE TABLE IF NOT EXISTS auth_staff_scopes (
            staff_id TEXT NOT NULL, scope_id TEXT NOT NULL,
            PRIMARY KEY(staff_id,scope_id),
            FOREIGN KEY(scope_id) REFERENCES auth_scopes(id)
        );
        CREATE TABLE IF NOT EXISTS auth_scope_audit (
            id TEXT PRIMARY KEY, actor_id TEXT NOT NULL, action TEXT NOT NULL,
            scope_id TEXT NOT NULL, subject_id TEXT NOT NULL, created_at INTEGER NOT NULL
        );
        ''')


def _admin(db, session_token: str):
    principal = _principal(db, session_token)
    if not principal or principal[1] != 'ADMIN':
        raise PermissionError('Administrator access required')
    return principal[0]


def _audit(db, actor, action, scope_id, subject):
    db.execute('INSERT INTO auth_scope_audit VALUES (?, ?, ?, ?, ?, ?)',
               (str(uuid.uuid4()), actor, action, scope_id, subject, int(time.time())))


def create_scope(path: Path, session_token: str, kind: str, label: str) -> str:
    label = label.strip()
    if kind not in {'TEAM', 'REGION'} or not label or len(label) > 120:
        raise ValueError('Invalid scope')
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('BEGIN IMMEDIATE')
        actor = _admin(db, session_token)
        scope_id = str(uuid.uuid4())
        db.execute('INSERT INTO auth_scopes VALUES (?, ?, ?)', (scope_id, kind, label))
        _audit(db, actor, 'SCOPE_CREATED', scope_id, scope_id)
        return scope_id


def grant_scope(path: Path, session_token: str, user_id: str, scope_id: str):
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('BEGIN IMMEDIATE')
        actor = _admin(db, session_token)
        if not db.execute("SELECT 1 FROM auth_users WHERE id=? AND role='IT_SUPPORT' AND active=1", (user_id,)).fetchone():
            raise ValueError('Active IT support account required')
        if not db.execute('SELECT 1 FROM auth_scopes WHERE id=?', (scope_id,)).fetchone():
            raise ValueError('Scope not found')
        db.execute('INSERT INTO auth_scope_grants VALUES (?, ?)', (user_id, scope_id))
        _audit(db, actor, 'SCOPE_GRANTED', scope_id, user_id)


def revoke_scope(path: Path, session_token: str, user_id: str, scope_id: str):
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        actor = _admin(db, session_token)
        result = db.execute('DELETE FROM auth_scope_grants WHERE user_id=? AND scope_id=?', (user_id, scope_id))
        if result.rowcount != 1:
            raise ValueError('Scope grant not found')
        _audit(db, actor, 'SCOPE_REVOKED', scope_id, user_id)


def assign_case_scope(auth_path: Path, data_path: Path, session_token: str, case_id: str, scope_id: str):
    # Authorize before revealing whether a case exists; recheck inside the write transaction.
    with closing(sqlite3.connect(auth_path, timeout=15)) as auth:
        _admin(auth, session_token)
    with closing(sqlite3.connect(_ro(data_path), uri=True, timeout=15)) as data:
        if not data.execute('SELECT 1 FROM sems_dispatch_cases WHERE case_id=?', (case_id,)).fetchone():
            raise ValueError('Case not found')
    with closing(sqlite3.connect(auth_path, timeout=15)) as db, db:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('BEGIN IMMEDIATE')
        actor = _admin(db, session_token)
        if not db.execute('SELECT 1 FROM auth_scopes WHERE id=?', (scope_id,)).fetchone():
            raise ValueError('Scope not found')
        db.execute('INSERT INTO auth_case_scopes VALUES (?, ?)', (case_id, scope_id))
        _audit(db, actor, 'CASE_SCOPE_ASSIGNED', scope_id, case_id)


def remove_case_scope(auth_path: Path, session_token: str, case_id: str, scope_id: str):
    with closing(sqlite3.connect(auth_path, timeout=15)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        actor = _admin(db, session_token)
        result = db.execute('DELETE FROM auth_case_scopes WHERE case_id=? AND scope_id=?', (case_id, scope_id))
        if result.rowcount != 1:
            raise ValueError('Case scope not found')
        _audit(db, actor, 'CASE_SCOPE_REMOVED', scope_id, case_id)


def assign_staff_scope(auth_path: Path, data_path: Path, session_token: str, staff_id: str, scope_id: str):
    with closing(sqlite3.connect(auth_path, timeout=15)) as auth:
        _admin(auth, session_token)
    with closing(sqlite3.connect(_ro(data_path), uri=True, timeout=15)) as data:
        if not data.execute("SELECT 1 FROM sems_dispatch_staff WHERE staff_id=? AND role='SURVEYOR'", (staff_id,)).fetchone():
            raise ValueError('Surveyor not found')
    with closing(sqlite3.connect(auth_path, timeout=15)) as db, db:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('BEGIN IMMEDIATE')
        actor = _admin(db, session_token)
        if not db.execute('SELECT 1 FROM auth_scopes WHERE id=?', (scope_id,)).fetchone():
            raise ValueError('Scope not found')
        db.execute('INSERT INTO auth_staff_scopes VALUES (?, ?)', (staff_id, scope_id))
        _audit(db, actor, 'SURVEYOR_SCOPE_ASSIGNED', scope_id, staff_id)


def remove_staff_scope(auth_path: Path, session_token: str, staff_id: str, scope_id: str):
    with closing(sqlite3.connect(auth_path, timeout=15)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        actor = _admin(db, session_token)
        result = db.execute('DELETE FROM auth_staff_scopes WHERE staff_id=? AND scope_id=?', (staff_id, scope_id))
        if result.rowcount != 1:
            raise ValueError('Surveyor scope not found')
        _audit(db, actor, 'SURVEYOR_SCOPE_REMOVED', scope_id, staff_id)


class ScopeInput(BaseModel):
    kind: Literal['TEAM', 'REGION']
    label: str = Field(min_length=1, max_length=120)


def create_scoped_dispatch_router(auth_path: Path, data_path: Path, trusted_origin: str | None = None) -> APIRouter:
    router = APIRouter(prefix='/api/secure-dispatch', route_class=RedactedAuthRoute)

    def admin_session(request: Request, write: bool = False) -> str:
        if write and (not trusted_origin or request.headers.get('origin') != trusted_origin):
            raise HTTPException(403, 'Origin denied')
        token = request.cookies.get(COOKIE, '')
        if not token or len(token) > 200:
            raise HTTPException(401, 'Authentication required')
        try:
            with closing(sqlite3.connect(_ro(auth_path), uri=True, timeout=15)) as db:
                principal = _principal(db, token)
            if not principal:
                raise HTTPException(401, 'Authentication required')
            if principal[1] != 'ADMIN':
                raise HTTPException(403, 'Administrator access required')
            if write and not hmac.compare_digest(request.headers.get('x-csrf-token', ''), csrf_for_session(token)):
                raise HTTPException(403, 'CSRF validation failed')
        except sqlite3.Error:
            raise HTTPException(503, 'Security service unavailable') from None
        return token

    def handle_write(action):
        try:
            return action()
        except PermissionError:
            raise HTTPException(403, 'Administrator access required') from None
        except ValueError:
            raise HTTPException(404, 'Scope or record not found') from None
        except sqlite3.IntegrityError:
            raise HTTPException(409, 'Scope assignment already exists') from None
        except sqlite3.Error:
            raise HTTPException(503, 'Scoped data unavailable') from None

    @contextmanager
    def scoped_read(request: Request):
        token = request.cookies.get(COOKIE, '')
        if not token or len(token) > 200:
            raise HTTPException(401, 'Authentication required')
        try:
            with closing(sqlite3.connect(_ro(auth_path), uri=True, timeout=15)) as db:
                db.execute('ATTACH DATABASE ? AS operational', (_ro(data_path),))
                db.execute('PRAGMA query_only=ON')
                db.execute('BEGIN')
                principal = _principal(db, token)
                if not principal:
                    raise HTTPException(401, 'Authentication required')
                if principal[1] not in {'ADMIN', 'IT_SUPPORT'}:
                    raise HTTPException(403, 'Access denied')
                if principal[1] == 'IT_SUPPORT' and not db.execute(
                        'SELECT 1 FROM auth_scope_grants WHERE user_id=? LIMIT 1', (principal[0],)).fetchone():
                    raise HTTPException(403, 'No operating scope assigned')
                db.row_factory = sqlite3.Row
                yield db, principal
        except sqlite3.Error:
            raise HTTPException(503, 'Scoped data unavailable') from None

    @router.get('/scope-audit')
    def scope_audit(request: Request, response: Response,
                    limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
        token = request.cookies.get(COOKIE, '')
        if not token or len(token) > 200:
            raise HTTPException(401, 'Authentication required')
        try:
            with closing(sqlite3.connect(_ro(auth_path), uri=True, timeout=15)) as db:
                db.execute('PRAGMA query_only=ON')
                db.execute('BEGIN')
                principal = _principal(db, token)
                if not principal:
                    raise HTTPException(401, 'Authentication required')
                if principal[1] != 'ADMIN':
                    raise HTTPException(403, 'Administrator access required')
                db.row_factory = sqlite3.Row
                total = db.execute('SELECT COUNT(*) FROM auth_scope_audit').fetchone()[0]
                rows = db.execute('''SELECT id,actor_id,action,scope_id,subject_id,created_at
                    FROM auth_scope_audit ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?''',
                    (limit, offset)).fetchall()
        except sqlite3.Error:
            raise HTTPException(503, 'Audit data unavailable') from None
        response.headers['Cache-Control'] = 'no-store'
        return {'total': total, 'limit': limit, 'offset': offset, 'items': [dict(row) for row in rows]}

    @router.get('/scopes')
    def list_scopes(request: Request, response: Response,
                    limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        admin_session(request)
        try:
            with closing(sqlite3.connect(_ro(auth_path), uri=True, timeout=15)) as db:
                db.row_factory = sqlite3.Row
                total = db.execute('SELECT COUNT(*) FROM auth_scopes').fetchone()[0]
                rows = db.execute('SELECT id,kind,label FROM auth_scopes ORDER BY label,id LIMIT ? OFFSET ?',
                                  (limit, offset)).fetchall()
        except sqlite3.Error:
            raise HTTPException(503, 'Scoped data unavailable') from None
        response.headers['Cache-Control'] = 'no-store'
        return {'total': total, 'limit': limit, 'offset': offset, 'items': [dict(row) for row in rows]}

    @router.post('/scopes', status_code=201)
    def new_scope(request: Request, payload: ScopeInput):
        token = admin_session(request, write=True)
        return {'scope_id': handle_write(lambda: create_scope(auth_path, token, payload.kind, payload.label))}

    @router.get('/scopes/{scope_id}/{resource}')
    def scope_members(scope_id: str, resource: Literal['grants', 'cases', 'surveyors'],
                      request: Request, response: Response,
                      limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        admin_session(request)
        # SQL identifiers come only from this fixed server-side mapping.
        table, column = {'grants': ('auth_scope_grants', 'user_id'),
                         'cases': ('auth_case_scopes', 'case_id'),
                         'surveyors': ('auth_staff_scopes', 'staff_id')}[resource]
        try:
            with closing(sqlite3.connect(_ro(auth_path), uri=True, timeout=15)) as db:
                if not db.execute('SELECT 1 FROM auth_scopes WHERE id=?', (scope_id,)).fetchone():
                    raise HTTPException(404, 'Scope not found')
                total = db.execute(f'SELECT COUNT(*) FROM {table} WHERE scope_id=?', (scope_id,)).fetchone()[0]
                rows = db.execute(f'SELECT {column} FROM {table} WHERE scope_id=? ORDER BY {column} LIMIT ? OFFSET ?',
                                  (scope_id, limit, offset)).fetchall()
        except sqlite3.Error:
            raise HTTPException(503, 'Scoped data unavailable') from None
        response.headers['Cache-Control'] = 'no-store'
        return {'total': total, 'limit': limit, 'offset': offset, 'items': [row[0] for row in rows]}

    @router.post('/scopes/{scope_id}/grants/{user_id}')
    def add_grant(scope_id: str, user_id: str, request: Request):
        token = admin_session(request, write=True)
        handle_write(lambda: grant_scope(auth_path, token, user_id, scope_id))
        return {'status': 'granted'}

    @router.delete('/scopes/{scope_id}/grants/{user_id}')
    def remove_grant(scope_id: str, user_id: str, request: Request):
        token = admin_session(request, write=True)
        handle_write(lambda: revoke_scope(auth_path, token, user_id, scope_id))
        return {'status': 'revoked'}

    @router.post('/scopes/{scope_id}/cases/{case_id}')
    def add_case(scope_id: str, case_id: str, request: Request):
        token = admin_session(request, write=True)
        handle_write(lambda: assign_case_scope(auth_path, data_path, token, case_id, scope_id))
        return {'status': 'assigned'}

    @router.delete('/scopes/{scope_id}/cases/{case_id}')
    def remove_case(scope_id: str, case_id: str, request: Request):
        token = admin_session(request, write=True)
        handle_write(lambda: remove_case_scope(auth_path, token, case_id, scope_id))
        return {'status': 'removed'}

    @router.post('/scopes/{scope_id}/surveyors/{staff_id}')
    def add_surveyor(scope_id: str, staff_id: str, request: Request):
        token = admin_session(request, write=True)
        handle_write(lambda: assign_staff_scope(auth_path, data_path, token, staff_id, scope_id))
        return {'status': 'assigned'}

    @router.delete('/scopes/{scope_id}/surveyors/{staff_id}')
    def remove_surveyor(scope_id: str, staff_id: str, request: Request):
        token = admin_session(request, write=True)
        handle_write(lambda: remove_staff_scope(auth_path, token, staff_id, scope_id))
        return {'status': 'removed'}

    @router.get('/tasks')
    def tasks(request: Request, response: Response,
              limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
              surveyor_id: str | None = Query(None, min_length=1, max_length=100),
              status: Literal['ASSIGNED', 'ACKNOWLEDGED', 'IN_PROGRESS', 'SUBMITTED_FOR_VERIFICATION',
                              'REWORK_REQUIRED', 'DEMO_VERIFIED_CLOSED', 'ON_HOLD', 'CANCELLED'] | None = None,
              q: str | None = Query(None, max_length=100), overdue: bool = False):
        with scoped_read(request) as (db, principal):
            where, args = '', ()
            if principal[1] == 'IT_SUPPORT':
                # A single granted scope must cover both sides of the task.
                where = ''' WHERE EXISTS (SELECT 1 FROM auth_scope_grants g
                    JOIN auth_case_scopes cs ON cs.scope_id=g.scope_id
                    JOIN auth_staff_scopes ss ON ss.scope_id=g.scope_id
                    WHERE g.user_id=? AND cs.case_id=t.case_id AND ss.staff_id=t.surveyor_id)'''
                args = (principal[0],)
            if surveyor_id is not None:
                where += (' AND' if where else ' WHERE') + ' t.surveyor_id=?'
                args += (surveyor_id,)
            if status is not None:
                where += (' AND' if where else ' WHERE') + ' t.task_status=?'
                args += (status,)
            if overdue:
                where += (' AND' if where else ' WHERE') + '''
                    datetime(t.due_at) < datetime('now') AND t.task_status NOT IN ('DEMO_VERIFIED_CLOSED','CANCELLED') '''
            if q and q.strip():
                escaped = q.strip().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
                case_columns = {row[1] for row in db.execute('PRAGMA operational.table_info(sems_dispatch_cases)')}
                match = '''(t.task_id LIKE ? ESCAPE '\\' OR t.case_id LIKE ? ESCAPE '\\'
                           OR t.surveyor_id LIKE ? ESCAPE '\\' '''
                term = '%' + escaped + '%'
                args += (term, term, term)
                if 'title' in case_columns:
                    match += '''OR EXISTS (SELECT 1 FROM operational.sems_dispatch_cases c
                        WHERE c.case_id=t.case_id AND c.title LIKE ? ESCAPE '\\')'''
                    args += (term,)
                where += (' AND' if where else ' WHERE') + match + ')'
            total = db.execute('SELECT COUNT(*) FROM operational.sems_dispatch_tasks t' + where, args).fetchone()[0]
            rows = db.execute('''SELECT t.task_id,t.case_id,t.surveyor_id,t.assigned_by,
                t.assigned_at,t.due_at,t.task_status,t.response_channel,t.updated_at
                FROM operational.sems_dispatch_tasks t''' + where +
                ' ORDER BY t.assigned_at DESC,t.task_id LIMIT ? OFFSET ?', (*args, limit, offset)).fetchall()
        response.headers['Cache-Control'] = 'no-store'
        return {'total': total, 'limit': limit, 'offset': offset,
                'actor_identities_verified': False, 'items': [dict(row) for row in rows]}

    @router.get('/assets')
    def assets(request: Request, response: Response,
               limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
               status: Literal['PASSED', 'REVIEW_REQUIRED'] | None = None,
               asset_type: Literal['substation', 'tower'] | None = None):
        with scoped_read(request) as (db, principal):
            where, args = '', ()
            if principal[1] == 'IT_SUPPORT':
                where = ''' WHERE EXISTS (SELECT 1 FROM operational.sems_dispatch_cases c
                    JOIN auth_case_scopes cs ON cs.case_id=c.case_id
                    JOIN auth_scope_grants g ON g.scope_id=cs.scope_id
                    WHERE c.submission_id=s.id AND g.user_id=?)'''
                args = (principal[0],)
            if status is not None:
                where += (' AND' if where else ' WHERE') + ' s.status=?'
                args += (status,)
            if asset_type is not None:
                where += (' AND' if where else ' WHERE') + ' LOWER(s.asset_type)=?'
                args += (asset_type,)
            total = db.execute('SELECT COUNT(*) FROM operational.submissions s' + where, args).fetchone()[0]
            rows = db.execute('''SELECT s.id,s.asset_code,s.asset_type,s.substation,s.bay_code,
                s.voltage_kv,s.latitude,s.longitude,s.status,s.created_at
                FROM operational.submissions s''' + where +
                ' ORDER BY s.created_at DESC,s.id LIMIT ? OFFSET ?', (*args, limit, offset)).fetchall()
        response.headers['Cache-Control'] = 'no-store'
        return {'total': total, 'limit': limit, 'offset': offset, 'items': [dict(row) for row in rows]}

    @router.get('/reference-review/{kind}')
    def reference_review(kind: Literal['transmission_line', 'reference_qc', 'reconciliation'],
                         request: Request, response: Response,
                         limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        with scoped_read(request) as (db, principal):
            where = ' WHERE r.kind=?'
            args = (kind,)
            if principal[1] == 'IT_SUPPORT':
                where += ''' AND EXISTS (SELECT 1 FROM operational.sems_dispatch_cases c
                    JOIN auth_case_scopes cs ON cs.case_id=c.case_id
                    JOIN auth_scope_grants g ON g.scope_id=cs.scope_id
                    WHERE c.submission_id=r.asset_id AND g.user_id=?)'''
                args += (principal[0],)
            total = db.execute('SELECT COUNT(*) FROM operational.sample_reference_review r' + where, args).fetchone()[0]
            rows = db.execute('SELECT r.record_id,r.asset_id,r.label,r.detail,r.status FROM operational.sample_reference_review r' + where +
                              ' ORDER BY r.record_id LIMIT ? OFFSET ?', (*args, limit, offset)).fetchall()
        response.headers['Cache-Control'] = 'no-store'
        return {'total': total, 'limit': limit, 'offset': offset, 'items': [dict(row) for row in rows],
                'notice': 'Sample records are unverified and require human review.'}

    @router.get('/asset-relationships')
    def asset_relationships(request: Request, response: Response,
                            limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        with scoped_read(request) as (db, principal):
            where, args = '', ()
            if principal[1] == 'IT_SUPPORT':
                where = ''' WHERE EXISTS (SELECT 1 FROM operational.sems_dispatch_cases c
                    JOIN auth_case_scopes cs ON cs.case_id=c.case_id
                    JOIN auth_scope_grants g ON g.scope_id=cs.scope_id
                    WHERE c.submission_id=r.from_asset_guid AND g.user_id=?)
                    AND EXISTS (SELECT 1 FROM operational.sems_dispatch_cases c
                    JOIN auth_case_scopes cs ON cs.case_id=c.case_id
                    JOIN auth_scope_grants g ON g.scope_id=cs.scope_id
                    WHERE c.submission_id=r.to_asset_guid AND g.user_id=?)'''
                args = (principal[0], principal[0])
            total = db.execute('SELECT COUNT(*) FROM operational.sems_asset_relationships r' + where, args).fetchone()[0]
            rows = db.execute('''SELECT r.relationship_guid,r.from_asset_guid,r.to_asset_guid,
                r.relationship_type,r.verification_status,r.created_at
                FROM operational.sems_asset_relationships r''' + where +
                ' ORDER BY r.created_at DESC,r.relationship_guid LIMIT ? OFFSET ?', (*args, limit, offset)).fetchall()
        response.headers['Cache-Control'] = 'no-store'
        return {'total': total, 'limit': limit, 'offset': offset, 'items': [dict(row) for row in rows],
                'notice': 'Relationships are unverified draft references.'}

    @router.get('/surveyors')
    def surveyors(request: Request, response: Response,
                  limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        with scoped_read(request) as (db, principal):
            where = " WHERE s.role='SURVEYOR'"
            args = ()
            if principal[1] == 'IT_SUPPORT':
                where += ''' AND EXISTS (SELECT 1 FROM auth_staff_scopes ss
                            JOIN auth_scope_grants sg ON sg.scope_id=ss.scope_id
                            WHERE ss.staff_id=s.staff_id AND sg.user_id=?)'''
                args = (principal[0],)
            total = db.execute('SELECT COUNT(*) FROM operational.sems_dispatch_staff s' + where, args).fetchone()[0]
            columns = {row[1] for row in db.execute('PRAGMA operational.table_info(sems_dispatch_staff)')}
            phone_column = 's.phone' if 'phone' in columns else "'' AS phone"
            rows = db.execute('''SELECT s.staff_id,s.display_name,s.team,s.active,s.created_at,''' + phone_column + '''
                FROM operational.sems_dispatch_staff s''' + where +
                ' ORDER BY s.display_name COLLATE NOCASE,s.staff_id LIMIT ? OFFSET ?', (*args, limit, offset)).fetchall()
        response.headers['Cache-Control'] = 'no-store'
        return {'total': total, 'limit': limit, 'offset': offset, 'items': [dict(row) for row in rows]}

    @router.get('/cases/{case_id}/events')
    def case_events(case_id: str, request: Request, response: Response,
                    limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
        with scoped_read(request) as (db, principal):
            allowed = db.execute('''SELECT 1 FROM operational.sems_dispatch_cases c
                WHERE c.case_id=? AND (?='ADMIN' OR EXISTS (
                    SELECT 1 FROM auth_case_scopes cs JOIN auth_scope_grants sg ON sg.scope_id=cs.scope_id
                    WHERE cs.case_id=c.case_id AND sg.user_id=?))''', (case_id, principal[1], principal[0])).fetchone()
            if not allowed:
                raise HTTPException(404, 'Case not found')
            total = db.execute('SELECT COUNT(*) FROM operational.sems_dispatch_events WHERE case_id=?', (case_id,)).fetchone()[0]
            rows = db.execute('''SELECT event_id,event_type,actor,note,evidence_reference,event_at
                FROM operational.sems_dispatch_events WHERE case_id=?
                ORDER BY event_at,event_id LIMIT ? OFFSET ?''', (case_id, limit, offset)).fetchall()
        response.headers['Cache-Control'] = 'no-store'
        return {'total': total, 'limit': limit, 'offset': offset,
                'actor_identities_verified': False, 'items': [dict(row) for row in rows]}

    @router.get('/cases')
    def cases(request: Request, response: Response,
              limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
              category: Literal['DESK_REVIEW', 'FIELD_REVISIT', 'REFERENCE_REVIEW'] | None = None):
        token = request.cookies.get(COOKIE, '')
        if not token or len(token) > 200:
            raise HTTPException(401, 'Authentication required')
        try:
            with closing(sqlite3.connect(_ro(auth_path), uri=True, timeout=15)) as db:
                db.execute('ATTACH DATABASE ? AS operational', (_ro(data_path),))
                db.execute('PRAGMA query_only=ON')
                db.execute('BEGIN')
                principal = _principal(db, token)
                if not principal:
                    raise HTTPException(401, 'Authentication required')
                if principal[1] == 'ADMIN':
                    where, args = '', ()
                elif principal[1] == 'IT_SUPPORT':
                    if not db.execute('SELECT 1 FROM auth_scope_grants WHERE user_id=? LIMIT 1', (principal[0],)).fetchone():
                        raise HTTPException(403, 'No operating scope assigned')
                    where = ''' WHERE EXISTS (SELECT 1 FROM auth_case_scopes cs
                               JOIN auth_scope_grants sg ON sg.scope_id=cs.scope_id
                               WHERE cs.case_id=c.case_id AND sg.user_id=?)'''
                    args = (principal[0],)
                else:
                    raise HTTPException(403, 'Access denied')
                if category is not None:
                    where += (' AND' if where else ' WHERE') + ' c.category=?'
                    args += (category,)
                total = db.execute('SELECT COUNT(*) FROM operational.sems_dispatch_cases c' + where, args).fetchone()[0]
                db.row_factory = sqlite3.Row
                rows = db.execute('''SELECT c.case_id,c.submission_id,c.rule_code,c.title,c.category,
                    c.priority,c.status,c.created_at,c.updated_at FROM operational.sems_dispatch_cases c''' + where +
                    ' ORDER BY c.created_at DESC,c.case_id LIMIT ? OFFSET ?', (*args, limit, offset)).fetchall()
        except sqlite3.Error:
            raise HTTPException(503, 'Scoped data unavailable') from None
        response.headers['Cache-Control'] = 'no-store'
        return {'total': total, 'limit': limit, 'offset': offset, 'items': [dict(row) for row in rows]}

    return router
