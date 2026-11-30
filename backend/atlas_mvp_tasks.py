"""Read-only scoped task queries for the isolated Atlas test service."""
import re
from datetime import datetime, timezone

from atlas_mvp_sessions import _digest
from atlas_mvp_ids import valid_ids

_STATUSES = {'ASSIGNED', 'ACKNOWLEDGED', 'IN_PROGRESS', 'SUBMITTED_FOR_VERIFICATION',
             'REWORK_REQUIRED', 'DEMO_VERIFIED_CLOSED', 'ON_HOLD', 'CANCELLED'}
_FIELDS = {'_id': 0, 'task_id': 1, 'case_id': 1, 'surveyor_id': 1, 'assigned_by': 1,
           'assigned_at': 1, 'due_at': 1, 'task_status': 1, 'response_channel': 1, 'updated_at': 1}


def list_tasks(client, db, token, *, limit=50, offset=0, surveyor_id=None, status=None, q=None, overdue=False):
    if not token or len(token) > 200:
        raise PermissionError('Authentication required')
    if not 1 <= limit <= 100 or offset < 0 or (status is not None and status not in _STATUSES):
        raise ValueError('Invalid request')
    if (surveyor_id is not None and not 1 <= len(surveyor_id) <= 100) or (q is not None and len(q) > 100):
        raise ValueError('Invalid request')

    def transaction(session):
        now = datetime.now(timezone.utc)
        login = db.auth_sessions.find_one({'_id': _digest(token), 'revoked': False,
                                           'expires_at': {'$gt': now}}, session=session)
        if not login:
            raise PermissionError('Authentication required')
        user = db.auth_users.find_one({'_id': login['user_id'], 'active': True,
                                       'credential_version': login['credential_version']}, session=session)
        if not user or user.get('role') not in ('ADMIN', 'IT_SUPPORT'):
            raise PermissionError('Authentication required')
        filters = []
        if user['role'] == 'IT_SUPPORT':
            scopes = valid_ids(db.auth_scope_grants.distinct('scope_id', {'user_id': user['_id']}, session=session))
            if not scopes:
                raise PermissionError('No operating scope assigned')
            pairs = []
            for scope in scopes:
                case_ids = valid_ids(db.auth_case_scopes.distinct('case_id', {'scope_id': scope}, session=session))
                staff_ids = valid_ids(db.auth_staff_scopes.distinct('staff_id', {'scope_id': scope}, session=session))
                if case_ids and staff_ids:
                    pairs.append({'case_id': {'$in': case_ids}, 'surveyor_id': {'$in': staff_ids}})
            filters.append({'$or': pairs} if pairs else {'task_id': {'$in': []}})
        if surveyor_id:
            filters.append({'surveyor_id': surveyor_id})
        if status:
            filters.append({'task_status': status})
        if overdue:
            filters.append({'due_at': {'$lt': now}, 'task_status': {'$nin': ['DEMO_VERIFIED_CLOSED', 'CANCELLED']}})
        if q and q.strip():
            pattern = re.escape(q.strip())
            case_ids = valid_ids(db.cases.distinct('case_id', {'title': {'$regex': pattern, '$options': 'i'}}, session=session))
            filters.append({'$or': [{'task_id': {'$regex': pattern, '$options': 'i'}},
                                    {'case_id': {'$regex': pattern, '$options': 'i'}},
                                    {'surveyor_id': {'$regex': pattern, '$options': 'i'}},
                                    {'case_id': {'$in': case_ids}}]})
        query = {'$and': filters} if filters else {}
        total = db.tasks.count_documents(query, session=session)
        items = list(db.tasks.find(query, _FIELDS, session=session)
                     .sort([('assigned_at', -1), ('task_id', 1)]).skip(offset).limit(limit))
        # Only resolve records referenced by tasks already authorized by the
        # same-scope query above. Do not expose unrelated staff or assets.
        case_ids = valid_ids([item.get('case_id') for item in items])
        staff_ids = valid_ids([item.get('surveyor_id') for item in items])
        cases = {row['case_id']: row for row in db.cases.find(
            {'case_id': {'$in': case_ids}}, {'_id': 0, 'case_id': 1, 'title': 1, 'submission_id': 1}, session=session)} if case_ids else {}
        staff = {row['staff_id']: row for row in db.staff.find(
            {'staff_id': {'$in': staff_ids}}, {'_id': 0, 'staff_id': 1, 'display_name': 1}, session=session)} if staff_ids else {}
        asset_ids = valid_ids([row.get('submission_id') for row in cases.values()])
        assets = {row['id']: row for row in db.assets.find(
            {'id': {'$in': asset_ids}}, {'_id': 0, 'id': 1, 'asset_code': 1, 'substation': 1}, session=session)} if asset_ids else {}
        for item in items:
            case = cases.get(item.get('case_id'), {})
            surveyor = staff.get(item.get('surveyor_id'), {})
            asset = assets.get(case.get('submission_id'), {})
            item['case_title'] = case.get('title')
            item['surveyor_name'] = surveyor.get('display_name')
            item['asset_code'] = asset.get('asset_code')
            item['asset_substation'] = asset.get('substation')
        return {'total': total, 'limit': limit, 'offset': offset, 'actor_identities_verified': False, 'items': items}

    with client.start_session() as session:
        return session.with_transaction(transaction)
