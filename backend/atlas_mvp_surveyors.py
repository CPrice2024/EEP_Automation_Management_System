"""Isolated Atlas surveyor read prototype; not an application endpoint."""
from datetime import datetime, timezone

from atlas_mvp_sessions import _digest
from atlas_mvp_ids import valid_ids

_FIELDS = {'_id': 0, 'staff_id': 1, 'display_name': 1, 'phone': 1,
           'team': 1, 'active': 1, 'created_at': 1}


def list_surveyors(client, database, token, *, limit=50, offset=0):
    """List surveyors visible to an authenticated administrator or support user."""
    if not token or len(token) > 200:
        raise PermissionError('Authentication required')
    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError('Invalid page')

    def transaction(session):
        login = database.auth_sessions.find_one(
            {'_id': _digest(token), 'revoked': False,
             'expires_at': {'$gt': datetime.now(timezone.utc)}}, session=session)
        if not login:
            raise PermissionError('Authentication required')
        user = database.auth_users.find_one(
            {'_id': login['user_id'], 'active': True,
             'credential_version': login['credential_version']}, session=session)
        if not user or user.get('role') not in {'ADMIN', 'IT_SUPPORT'}:
            raise PermissionError('Authentication required')
        query = {'role': 'SURVEYOR'}
        if user['role'] == 'IT_SUPPORT':
            scopes = valid_ids(database.auth_scope_grants.distinct('scope_id', {'user_id': user['_id']}, session=session))
            if not scopes:
                raise PermissionError('No operating scope assigned')
            staff = database.auth_staff_scopes.distinct('staff_id', {'scope_id': {'$in': scopes}}, session=session)
            query['staff_id'] = {'$in': valid_ids(staff)}
        total = database.staff.count_documents(query, session=session)
        items = list(database.staff.find(query, _FIELDS, session=session)
                     .sort([('display_name', 1), ('staff_id', 1)]).skip(offset).limit(limit))
        return {'total': total, 'limit': limit, 'offset': offset, 'items': items}

    with client.start_session() as session:
        return session.with_transaction(transaction)
