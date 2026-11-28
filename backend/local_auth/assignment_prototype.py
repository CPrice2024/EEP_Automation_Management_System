"""Unregistered assignment prototype for isolated tests; not an operational route."""
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .flows import _principal


def assign_case(auth_path: Path, data_path: Path, token: str, case_id: str,
                surveyor_id: str, due_at: datetime) -> str:
    if due_at.tzinfo is None or due_at.utcoffset() is None or due_at <= datetime.now(timezone.utc):
        raise ValueError('A future timezone-aware deadline is required')
    if auth_path.resolve().samefile(data_path.resolve()):
        raise ValueError('Separate databases are required')
    with closing(sqlite3.connect(auth_path, timeout=15, uri=True)) as db, db:
        db.execute('ATTACH DATABASE ? AS operational', (data_path.resolve().as_uri() + '?mode=rw',))
        db.execute('BEGIN IMMEDIATE')
        principal = _principal(db, token)
        if not principal or principal[1] not in {'ADMIN', 'IT_SUPPORT'}:
            raise PermissionError('Access denied')
        if principal[1] == 'IT_SUPPORT' and not db.execute('''
            SELECT 1 FROM auth_scope_grants g
            JOIN auth_case_scopes c ON c.scope_id=g.scope_id
            JOIN auth_staff_scopes s ON s.scope_id=g.scope_id
            WHERE g.user_id=? AND c.case_id=? AND s.staff_id=?''',
                (principal[0], case_id, surveyor_id)).fetchone():
            raise PermissionError('Access denied')
        case = db.execute('SELECT status FROM operational.sems_dispatch_cases WHERE case_id=?', (case_id,)).fetchone()
        person = db.execute("SELECT 1 FROM operational.sems_dispatch_staff WHERE staff_id=? AND role='SURVEYOR' AND active=1", (surveyor_id,)).fetchone()
        if not case or not person:
            raise ValueError('Case or active surveyor not found')
        if case[0] != 'OPEN' or db.execute('SELECT 1 FROM operational.sems_dispatch_tasks WHERE case_id=?', (case_id,)).fetchone():
            raise ValueError('Case is already assigned or not open')
        task_id, event_id = str(uuid.uuid4()), str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        db.execute('''INSERT INTO operational.sems_dispatch_tasks
            (task_id,case_id,surveyor_id,assigned_by,assigned_at,due_at,task_status,response_channel,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?)''',
            (task_id, case_id, surveyor_id, principal[0], now, due_at.astimezone(timezone.utc).isoformat(), 'ASSIGNED', 'PORTAL', now))
        db.execute("UPDATE operational.sems_dispatch_cases SET status='ASSIGNED',updated_at=? WHERE case_id=?", (now, case_id))
        db.execute('''INSERT INTO operational.sems_dispatch_events
            (event_id,case_id,task_id,actor,event_type,note,evidence_reference,event_at)
            VALUES (?,?,?,?,?,?,?,?)''', (event_id, case_id, task_id, principal[0], 'ASSIGNED', '', '', now))
        return task_id
