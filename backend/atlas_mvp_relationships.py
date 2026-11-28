"""Read draft asset relationships in the isolated Atlas preview.

Both endpoints must be accessible to IT Support. The collection contains
unverified references; this reader does not approve or mutate relationships.
"""
from datetime import datetime, timezone

from atlas_mvp_sessions import _digest
from atlas_mvp_ids import valid_ids


def list_relationships(client, database, token, *, limit=50, offset=0):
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
        query = {}
        if user['role'] == 'IT_SUPPORT':
            scopes = valid_ids(database.auth_scope_grants.distinct('scope_id', {'user_id': user['_id']}, session=session))
            if not scopes:
                raise PermissionError('No operating scope assigned')
            cases = valid_ids(database.auth_case_scopes.distinct('case_id', {'scope_id': {'$in': scopes}}, session=session))
            asset_ids = database.cases.distinct('submission_id', {'case_id': {'$in': cases}}, session=session)
            # Ignore null and non-string source references to avoid null/missing matches.
            asset_ids = valid_ids(asset_ids)
            query = {'from_asset_guid': {'$in': asset_ids}, 'to_asset_guid': {'$in': asset_ids}}
        fields = {'_id': 0, 'relationship_guid': 1, 'from_asset_guid': 1, 'to_asset_guid': 1,
                  'relationship_type': 1, 'verification_status': 1, 'created_at': 1}
        total = database.asset_relationships.count_documents(query, session=session)
        items = list(database.asset_relationships.find(query, fields, session=session)
                     .sort([('created_at', -1), ('relationship_guid', 1)]).skip(offset).limit(limit))
        return {'total': total, 'limit': limit, 'offset': offset, 'items': items,
                'notice': 'Relationships are unverified draft references.'}

    with client.start_session() as session:
        return session.with_transaction(transaction)
