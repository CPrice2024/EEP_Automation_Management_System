"""Synthetic-only Atlas surveyor registration, assignment and progress."""
import re
from datetime import datetime, timezone
from uuid import uuid4

from pymongo import ReturnDocument

from atlas_mvp_sessions import _digest
from atlas_mvp_ids import valid_ids

_TRANSITIONS = {('ASSIGNED', 'ACKNOWLEDGE'): 'ACKNOWLEDGED', ('ACKNOWLEDGED', 'START'): 'IN_PROGRESS',
    ('IN_PROGRESS', 'SUBMIT'): 'SUBMITTED_FOR_VERIFICATION', ('IN_PROGRESS', 'HOLD'): 'ON_HOLD',
    ('ON_HOLD', 'RESUME'): 'IN_PROGRESS', **{(state, 'CANCEL'): 'CANCELLED'
    for state in ('ASSIGNED', 'ACKNOWLEDGED', 'IN_PROGRESS', 'ON_HOLD')}}


def _principal(db, token, session):
    if not token or len(token) > 200:
        raise PermissionError('Access denied')
    now = datetime.now(timezone.utc)
    login = db.auth_sessions.find_one_and_update(
        {'_id': _digest(token), 'revoked': False, 'expires_at': {'$gt': now}},
        {'$set': {'last_authorized_at': now}}, return_document=ReturnDocument.AFTER, session=session)
    if not login:
        raise PermissionError('Access denied')
    user = db.auth_users.find_one_and_update(
        {'_id': login['user_id'], 'active': True, 'credential_version': login['credential_version'],
         'role': {'$in': ['ADMIN', 'IT_SUPPORT']}}, {'$set': {'last_authorized_at': now}},
        return_document=ReturnDocument.AFTER, session=session)
    if not user:
        raise PermissionError('Access denied')
    return user, now


def _touch(collection, query, session, now):
    return collection.find_one_and_update(query, {'$set': {'last_dispatch_check_at': now}},
                                          return_document=ReturnDocument.AFTER, session=session)


def _authorize_pair(db, user, case_id, staff_id, session, now):
    if user['role'] == 'ADMIN':
        return
    scopes = valid_ids(db.auth_scope_grants.distinct('scope_id', {'user_id': user['_id']}, session=session))
    for scope in scopes:
        if (_touch(db.auth_scope_grants, {'user_id': user['_id'], 'scope_id': scope}, session, now)
            and _touch(db.auth_case_scopes, {'case_id': case_id, 'scope_id': scope}, session, now)
            and _touch(db.auth_staff_scopes, {'staff_id': staff_id, 'scope_id': scope}, session, now)):
            return
    raise PermissionError('Access denied')


def list_surveyor_scopes(client, db, token):
    def transaction(session):
        user, _ = _principal(db, token, session)
        query = {}
        if user['role'] == 'IT_SUPPORT':
            query = {'_id': {'$in': valid_ids(db.auth_scope_grants.distinct('scope_id', {'user_id': user['_id']}, session=session))}}
        rows = list(db.auth_scopes.find(query, {'kind': 1, 'label': 1}, session=session).sort([('label', 1), ('_id', 1)]).limit(100))
        return {'items': [{'id': item['_id'], 'kind': item['kind'], 'label': item['label']} for item in rows]}
    with client.start_session() as session:
        return session.with_transaction(transaction)


def register_surveyor(client, db, token, name, phone, scope_id):
    name, phone = name.strip(), phone.strip()
    if not name or len(name) > 120 or not re.fullmatch(r'\+?[0-9 ()-]{7,30}', phone) or sum(c.isdigit() for c in phone) < 7:
        raise ValueError('Invalid surveyor')
    staff_id = str(uuid4())
    def transaction(session):
        user, now = _principal(db, token, session)
        if user['role'] == 'IT_SUPPORT' and not _touch(db.auth_scope_grants,
                {'user_id': user['_id'], 'scope_id': scope_id}, session, now):
            raise PermissionError('Access denied')
        scope = _touch(db.auth_scopes, {'_id': scope_id}, session, now)
        if not scope:
            raise PermissionError('Access denied')
        db.staff.insert_one({'staff_id': staff_id, 'display_name': name, 'phone': phone, 'role': 'SURVEYOR',
            'team': scope['label'] if scope['kind'] == 'TEAM' else '', 'active': True, 'created_at': now}, session=session)
        db.auth_staff_scopes.insert_one({'staff_id': staff_id, 'scope_id': scope_id}, session=session)
        db.auth_security_events.insert_one({'_id': str(uuid4()), 'actor_id': user['_id'], 'scope_id': scope_id,
            'target_id': staff_id, 'event_type': 'SAMPLE_SURVEYOR_REGISTERED', 'created_at': now}, session=session)
        return staff_id
    with client.start_session() as session:
        return session.with_transaction(transaction)


def assign_case(client, db, token, case_id, staff_id, due_at):
    if due_at.tzinfo is None or due_at.utcoffset() is None or due_at <= datetime.now(timezone.utc):
        raise ValueError('A future deadline is required')
    task_id = str(uuid4())
    def transaction(session):
        user, now = _principal(db, token, session)
        _authorize_pair(db, user, case_id, staff_id, session, now)
        person = _touch(db.staff, {'staff_id': staff_id, 'role': 'SURVEYOR', 'active': True}, session, now)
        if not person or db.tasks.find_one({'case_id': case_id}, {'_id': 1}, session=session):
            raise ValueError('Case or surveyor unavailable')
        case = db.cases.find_one_and_update({'case_id': case_id, 'status': 'OPEN'},
            {'$set': {'status': 'ASSIGNED', 'updated_at': now}}, return_document=ReturnDocument.AFTER, session=session)
        if not case:
            raise ValueError('Case or surveyor unavailable')
        db.tasks.insert_one({'task_id': task_id, 'case_id': case_id, 'surveyor_id': staff_id, 'assigned_by': user['_id'],
            'assigned_at': now, 'due_at': due_at.astimezone(timezone.utc), 'task_status': 'ASSIGNED',
            'response_channel': 'PORTAL', 'updated_at': now}, session=session)
        db.case_events.insert_one({'event_id': str(uuid4()), 'case_id': case_id, 'task_id': task_id,
            'actor': user['_id'], 'event_type': 'ASSIGNED', 'note': '', 'evidence_reference': '', 'event_at': now}, session=session)
        return task_id
    with client.start_session() as session:
        return session.with_transaction(transaction)


def record_progress(client, db, token, task_id, action, evidence, note):
    evidence, note = evidence.strip(), note.strip()
    if (len(evidence) > 500 or len(note) > 1200 or (action == 'SUBMIT' and not evidence)
            or (action in ('HOLD', 'RESUME', 'CANCEL') and not note)):
        raise ValueError('Invalid action or evidence')
    def transaction(session):
        user, now = _principal(db, token, session)
        task = db.tasks.find_one({'task_id': task_id}, session=session)
        if not task:
            raise PermissionError('Access denied')
        _authorize_pair(db, user, task['case_id'], task['surveyor_id'], session, now)
        current = task['task_status']
        next_status = _TRANSITIONS.get((current, action))
        if not next_status:
            raise ValueError('Invalid transition')
        case = db.cases.update_one({'case_id': task['case_id'], 'status': current},
                                   {'$set': {'status': next_status, 'updated_at': now}}, session=session)
        changed = db.tasks.update_one({'task_id': task_id, 'task_status': current},
                                      {'$set': {'task_status': next_status, 'updated_at': now}}, session=session)
        if case.modified_count != 1 or changed.modified_count != 1:
            raise ValueError('Invalid transition')
        db.case_events.insert_one({'event_id': str(uuid4()), 'case_id': task['case_id'], 'task_id': task_id,
            'actor': user['_id'], 'event_type': action, 'note': note, 'evidence_reference': evidence, 'event_at': now}, session=session)
        return next_status
    with client.start_session() as session:
        return session.with_transaction(transaction)
