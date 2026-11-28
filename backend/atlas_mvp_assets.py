"""Scoped, read-only asset listing for isolated Atlas preview data."""
from datetime import datetime, timezone
import math
import re

from atlas_mvp_sessions import _digest
from atlas_mvp_ids import valid_ids

_FIELDS = {'_id': 0, 'id': 1, 'asset_code': 1, 'asset_type': 1, 'substation': 1,
           'bay_code': 1, 'voltage_kv': 1, 'latitude': 1, 'longitude': 1,
           'status': 1, 'created_at': 1, 'source_type': 1, 'source_data.remarks': 1}


def _reference_voltage(remarks):
    """Read only an unambiguous, explicitly labelled leading voltage."""
    if not isinstance(remarks, str):
        return None
    match = re.match(r'^\s*(\d+(?:\.\d+)?)\s*kV\s*(?:;|$)', remarks, re.IGNORECASE)
    if not match or re.search(r'\b\d+(?:\.\d+)?\s*kV\b', remarks[match.end():], re.IGNORECASE):
        return None
    value = float(match.group(1))
    return value if math.isfinite(value) and value > 0 else None


def _present_asset(item):
    source_data = item.pop('source_data', None)
    if item.get('source_type') == 'ADDIS_UNVERIFIED_REFERENCE' and item.get('voltage_kv') is None:
        voltage = _reference_voltage(source_data.get('remarks') if isinstance(source_data, dict) else None)
        if voltage is not None:
            item['voltage_kv'] = voltage
            item['voltage_source'] = 'reference_remarks'
    return item


def list_assets(client, database, token, *, limit=50, offset=0, status=None, asset_type=None):
    if not token or len(token) > 200:
        raise PermissionError('Authentication required')
    if (not 1 <= limit <= 100 or offset < 0 or status not in (None, 'PASSED', 'REVIEW_REQUIRED')
            or asset_type not in (None, 'substation', 'tower')):
        raise ValueError('Invalid request')

    def transaction(session):
        login = database.auth_sessions.find_one({'_id': _digest(token), 'revoked': False,
            'expires_at': {'$gt': datetime.now(timezone.utc)}}, session=session)
        if not login:
            raise PermissionError('Authentication required')
        user = database.auth_users.find_one({'_id': login['user_id'], 'active': True,
            'credential_version': login['credential_version']}, session=session)
        if not user or user.get('role') not in ('ADMIN', 'IT_SUPPORT'):
            raise PermissionError('Authentication required')
        query = {}
        if user['role'] == 'IT_SUPPORT':
            scopes = valid_ids(database.auth_scope_grants.distinct('scope_id', {'user_id': user['_id']}, session=session))
            if not scopes:
                raise PermissionError('No operating scope assigned')
            cases = valid_ids(database.auth_case_scopes.distinct('case_id', {'scope_id': {'$in': scopes}}, session=session))
            assets = database.cases.distinct('submission_id', {'case_id': {'$in': cases}}, session=session)
            # MongoDB matches null against missing fields; never let malformed
            # case links make an asset without a usable ID visible to support.
            query['id'] = {'$in': valid_ids(assets)}
        if status:
            query['status'] = status
        if asset_type:
            query['asset_type'] = {'$regex': f'^{asset_type}$', '$options': 'i'}
        total = database.assets.count_documents(query, session=session)
        items = list(database.assets.find(query, _FIELDS, session=session)
                     .sort([('created_at', -1), ('id', 1)]).skip(offset).limit(limit))
        items = [_present_asset(item) for item in items]
        return {'total': total, 'limit': limit, 'offset': offset, 'items': items}

    with client.start_session() as session:
        return session.with_transaction(transaction)
