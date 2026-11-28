"""Scoped synthetic reference-review records; never verifies or changes sources."""
from datetime import datetime, timezone

from atlas_mvp_sessions import _digest
from atlas_mvp_ids import valid_ids

KINDS = frozenset({'transmission_line', 'reference_qc', 'reconciliation'})


def list_records(client, database, token, *, kind, limit=50, offset=0):
    if not token or len(token) > 200:
        raise PermissionError('Authentication required')
    if kind not in KINDS or not 1 <= limit <= 100 or offset < 0:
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
        query = {'kind': kind}
        if user['role'] == 'IT_SUPPORT':
            scopes = valid_ids(database.auth_scope_grants.distinct('scope_id', {'user_id': user['_id']}, session=session))
            if not scopes:
                raise PermissionError('No operating scope assigned')
            cases = valid_ids(database.auth_case_scopes.distinct('case_id', {'scope_id': {'$in': scopes}}, session=session))
            assets = database.cases.distinct('submission_id', {'case_id': {'$in': cases}}, session=session)
            query['asset_id'] = {'$in': valid_ids(assets)}
        fields = {'_id': 0, 'record_id': 1, 'asset_id': 1, 'label': 1, 'detail': 1, 'status': 1}
        total = database.reference_review.count_documents(query, session=session)
        items = list(database.reference_review.find(query, fields, session=session)
                     .sort([('record_id', 1)]).skip(offset).limit(limit))
        return {'total': total, 'limit': limit, 'offset': offset, 'items': items,
                'notice': 'Sample records are unverified and require human review.'}

    with client.start_session() as session:
        return session.with_transaction(transaction)
