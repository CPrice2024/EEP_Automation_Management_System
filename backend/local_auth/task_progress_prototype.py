"""Sample-only task progress, never registered on the operational app."""
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .flows import _principal

TRANSITIONS = {
    ('ASSIGNED', 'ACKNOWLEDGE'): 'ACKNOWLEDGED',
    ('ACKNOWLEDGED', 'START'): 'IN_PROGRESS',
    ('IN_PROGRESS', 'SUBMIT'): 'SUBMITTED_FOR_VERIFICATION',
    ('IN_PROGRESS', 'HOLD'): 'ON_HOLD',
    ('ON_HOLD', 'RESUME'): 'IN_PROGRESS',
    ('ASSIGNED', 'CANCEL'): 'CANCELLED',
    ('ACKNOWLEDGED', 'CANCEL'): 'CANCELLED',
    ('IN_PROGRESS', 'CANCEL'): 'CANCELLED',
    ('ON_HOLD', 'CANCEL'): 'CANCELLED',
}


def record_progress(auth: Path, data: Path, token: str, task_id: str, action: str, evidence: str, note: str = '') -> str:
    evidence = evidence.strip()
    note = note.strip()
    if (action not in {'ACKNOWLEDGE', 'START', 'SUBMIT', 'HOLD', 'RESUME', 'CANCEL'} or
            len(evidence) > 500 or len(note) > 1200 or (action == 'SUBMIT' and not evidence) or
            (action in {'HOLD', 'RESUME', 'CANCEL'} and not note)):
        raise ValueError('Invalid action or missing evidence')
    if auth.resolve().samefile(data.resolve()):
        raise ValueError('Separate databases are required')
    with closing(sqlite3.connect(auth, timeout=15, uri=True)) as db, db:
        db.execute('ATTACH DATABASE ? AS operational', (data.resolve().as_uri() + '?mode=rw',))
        db.execute('BEGIN IMMEDIATE')
        principal = _principal(db, token)
        if not principal or principal[1] not in {'ADMIN', 'IT_SUPPORT'}:
            raise PermissionError('Access denied')
        row = db.execute('''SELECT t.case_id,t.surveyor_id,t.task_status,c.status
            FROM operational.sems_dispatch_tasks t JOIN operational.sems_dispatch_cases c ON c.case_id=t.case_id
            WHERE t.task_id=?''', (task_id,)).fetchone()
        if not row:
            raise PermissionError('Access denied')
        if principal[1] == 'IT_SUPPORT' and not db.execute('''
            SELECT 1 FROM auth_scope_grants g JOIN auth_case_scopes c ON c.scope_id=g.scope_id
            JOIN auth_staff_scopes s ON s.scope_id=g.scope_id
            WHERE g.user_id=? AND c.case_id=? AND s.staff_id=?''', (principal[0], row[0], row[1])).fetchone():
            raise PermissionError('Access denied')
        next_status = TRANSITIONS.get((row[2], action))
        if not next_status or row[2] != row[3]:
            raise ValueError('Invalid task transition')
        now = datetime.now(timezone.utc).isoformat()
        db.execute('UPDATE operational.sems_dispatch_tasks SET task_status=?,updated_at=? WHERE task_id=?', (next_status, now, task_id))
        db.execute('UPDATE operational.sems_dispatch_cases SET status=?,updated_at=? WHERE case_id=?', (next_status, now, row[0]))
        db.execute('''INSERT INTO operational.sems_dispatch_events
            (event_id,case_id,task_id,actor,event_type,note,evidence_reference,event_at)
            VALUES (?,?,?,?,?,?,?,?)''', (str(uuid.uuid4()), row[0], task_id, principal[0], action, note, evidence, now))
        return next_status
