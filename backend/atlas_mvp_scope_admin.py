"""Atlas test-only scope administration with verified administrator audit."""
from datetime import datetime, timezone
from uuid import uuid4

from pymongo import ReturnDocument

from atlas_mvp_sessions import _digest


def _admin(database, token, session):
    if not token or len(token) > 200:
        raise PermissionError('Administrator access required')
    now = datetime.now(timezone.utc)
    login = database.auth_sessions.find_one_and_update(
        {'_id': _digest(token), 'revoked': False, 'expires_at': {'$gt': now}},
        {'$set': {'last_authorized_at': now}}, return_document=ReturnDocument.AFTER, session=session)
    if not login:
        raise PermissionError('Administrator access required')
    user = database.auth_users.find_one_and_update(
        {'_id': login['user_id'], 'role': 'ADMIN', 'active': True,
         'credential_version': login['credential_version']},
        {'$set': {'last_authorized_at': now}}, return_document=ReturnDocument.AFTER, session=session)
    if not user:
        raise PermissionError('Administrator access required')
    return user['_id'], now


def _event(database, session, actor, now, action, scope_id, subject):
    database.auth_security_events.insert_one({
        '_id': str(uuid4()), 'actor_id': actor, 'event_type': action,
        'scope_id': scope_id, 'target_id': subject, 'created_at': now,
    }, session=session)


def list_admin_records(client, database, token, resource, *, limit=50, offset=0):
    if resource not in ('accounts', 'scopes') or not 1 <= limit <= 100 or offset < 0:
        raise ValueError('Invalid request')
    collection = database.auth_users if resource == 'accounts' else database.auth_scopes
    fields = {'username': 1, 'role': 1, 'active': 1} if resource == 'accounts' else {'kind': 1, 'label': 1}

    def transaction(session):
        _admin(database, token, session)
        total = collection.count_documents({}, session=session)
        rows = list(collection.find({}, fields, session=session).sort('_id', 1).skip(offset).limit(limit))
        for row in rows:
            row['id'] = row.pop('_id')
        return {'total': total, 'items': rows, 'limit': limit, 'offset': offset}

    with client.start_session() as session:
        return session.with_transaction(transaction)


def create_scope(client, database, token, kind, label):
    label = label.strip()
    if kind not in ('TEAM', 'REGION') or not label or len(label) > 120:
        raise ValueError('Invalid scope')
    scope_id = str(uuid4())

    def transaction(session):
        actor, now = _admin(database, token, session)
        database.auth_scopes.insert_one({'_id': scope_id, 'kind': kind, 'label': label}, session=session)
        _event(database, session, actor, now, 'SCOPE_CREATED', scope_id, scope_id)
        return scope_id

    with client.start_session() as session:
        return session.with_transaction(transaction)


def list_scope_audit(client, database, token, *, limit=20, offset=0):
    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError('Invalid request')

    def transaction(session):
        _admin(database, token, session)
        query = {'scope_id': {'$exists': True}}
        fields = {'actor_id': 1, 'event_type': 1, 'scope_id': 1, 'target_id': 1, 'created_at': 1}
        total = database.auth_security_events.count_documents(query, session=session)
        rows = list(database.auth_security_events.find(query, fields, session=session)
                    .sort([('created_at', -1), ('_id', -1)]).skip(offset).limit(limit))
        return {'total': total, 'limit': limit, 'offset': offset, 'items': [
            {'id': item['_id'], 'actor_id': item['actor_id'], 'action': item['event_type'],
             'scope_id': item['scope_id'], 'subject_id': item['target_id'],
             'created_at': int((item['created_at'] if item['created_at'].tzinfo else item['created_at'].replace(tzinfo=timezone.utc)).timestamp())} for item in rows]}

    with client.start_session() as session:
        return session.with_transaction(transaction)


def change_mapping(client, database, token, scope_id, resource, subject_id, *, remove=False):
    if resource not in ('grants', 'cases', 'surveyors') or not scope_id or not subject_id:
        raise ValueError('Invalid mapping')
    if len(scope_id) > 100 or len(subject_id) > 100:
        raise ValueError('Invalid mapping')
    mappings = {'grants': (database.auth_scope_grants, 'user_id'),
                'cases': (database.auth_case_scopes, 'case_id'),
                'surveyors': (database.auth_staff_scopes, 'staff_id')}
    collection, key = mappings[resource]

    def transaction(session):
        actor, now = _admin(database, token, session)
        scope = database.auth_scopes.find_one_and_update(
            {'_id': scope_id}, {'$set': {'last_mapping_at': now}},
            return_document=ReturnDocument.AFTER, session=session)
        if not scope:
            raise ValueError('Scope or record not found')
        if not remove:
            target_collection, query = {
                'grants': (database.auth_users, {'_id': subject_id, 'role': 'IT_SUPPORT', 'active': True}),
                'cases': (database.cases, {'case_id': subject_id}),
                'surveyors': (database.staff, {'staff_id': subject_id, 'role': 'SURVEYOR'}),
            }[resource]
            if not target_collection.find_one_and_update(
                    query, {'$set': {'last_scope_mapping_at': now}},
                    return_document=ReturnDocument.AFTER, session=session):
                raise ValueError('Scope or record not found')
            collection.insert_one({key: subject_id, 'scope_id': scope_id}, session=session)
        elif collection.delete_one({key: subject_id, 'scope_id': scope_id}, session=session).deleted_count != 1:
            raise ValueError('Scope or record not found')
        _event(database, session, actor, now, 'SCOPE_LINK_REMOVED' if remove else 'SCOPE_LINK_ADDED',
               scope_id, subject_id)

    with client.start_session() as session:
        session.with_transaction(transaction)
