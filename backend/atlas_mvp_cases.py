"""Unwired, read-only Atlas case access for synthetic MVP tests.

This does not authorize HTTP requests or make the preview use MongoDB.
"""
from datetime import datetime, timezone

from atlas_mvp_sessions import _digest
from atlas_mvp_ids import valid_ids

_FIELDS = {'_id': 0, 'case_id': 1, 'submission_id': 1, 'rule_code': 1,
           'title': 1, 'category': 1, 'priority': 1, 'status': 1,
           'created_at': 1, 'updated_at': 1}


def list_cases(client, database, token, *, limit=50, offset=0, category=None):
    """Return a consistent page scoped to an authenticated test principal."""
    if not token or len(token) > 200:
        raise PermissionError('Authentication required')
    if not 1 <= limit <= 100 or offset < 0 or category not in (None, 'DESK_REVIEW', 'FIELD_REVISIT', 'REFERENCE_REVIEW'):
        raise ValueError('Invalid page')

    def transaction(session):
        now = datetime.now(timezone.utc)
        login = database.auth_sessions.find_one(
            {'_id': _digest(token), 'revoked': False, 'expires_at': {'$gt': now}}, session=session)
        if not login:
            raise PermissionError('Authentication required')
        user = database.auth_users.find_one({'_id': login['user_id'], 'active': True,
            'credential_version': login['credential_version']}, session=session)
        if not user or user.get('role') not in {'ADMIN', 'IT_SUPPORT'}:
            raise PermissionError('Authentication required')
        query = {}
        if user['role'] == 'IT_SUPPORT':
            scopes = valid_ids(database.auth_scope_grants.distinct('scope_id', {'user_id': user['_id']}, session=session))
            if not scopes:
                raise PermissionError('No operating scope assigned')
            cases = database.auth_case_scopes.distinct('case_id', {'scope_id': {'$in': scopes}}, session=session)
            query = {'case_id': {'$in': valid_ids(cases)}}
        if category:
            query['category'] = category
        total = database.cases.count_documents(query, session=session)
        items = list(database.cases.find(query, _FIELDS, session=session)
                     .sort([('created_at', -1), ('case_id', 1)]).skip(offset).limit(limit))
        return {'total': total, 'limit': limit, 'offset': offset, 'items': items}

    with client.start_session() as session:
        return session.with_transaction(transaction)


def list_case_events(client, database, token, case_id, *, limit=20, offset=0):
    if not token or len(token) > 200:
        raise PermissionError('Authentication required')
    if not case_id or len(case_id) > 100 or not 1 <= limit <= 100 or offset < 0:
        raise ValueError('Invalid request')

    def transaction(session):
        login = database.auth_sessions.find_one({'_id': _digest(token), 'revoked': False,
            'expires_at': {'$gt': datetime.now(timezone.utc)}}, session=session)
        if not login:
            raise PermissionError('Authentication required')
        user = database.auth_users.find_one({'_id': login['user_id'], 'active': True,
            'credential_version': login['credential_version']}, session=session)
        if not user or user.get('role') not in {'ADMIN', 'IT_SUPPORT'}:
            raise PermissionError('Authentication required')
        if user['role'] == 'IT_SUPPORT':
            scopes = valid_ids(database.auth_scope_grants.distinct('scope_id', {'user_id': user['_id']}, session=session))
            if not scopes:
                raise PermissionError('No operating scope assigned')
            if not database.auth_case_scopes.find_one({'scope_id': {'$in': scopes}, 'case_id': case_id}, session=session):
                raise ValueError('Case unavailable')
        if not database.cases.find_one({'case_id': case_id}, {'_id': 1}, session=session):
            raise ValueError('Case unavailable')
        query = {'case_id': case_id}
        fields = {'_id': 0, 'event_id': 1, 'event_type': 1, 'actor': 1, 'note': 1,
                  'evidence_reference': 1, 'event_at': 1}
        total = database.case_events.count_documents(query, session=session)
        items = list(database.case_events.find(query, fields, session=session)
                     .sort([('event_at', 1), ('event_id', 1)]).skip(offset).limit(limit))
        return {'total': total, 'limit': limit, 'offset': offset, 'items': items,
                'actor_identities_verified': False}

    with client.start_session() as session:
        return session.with_transaction(transaction)
