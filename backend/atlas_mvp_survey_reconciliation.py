"""Administrator-reviewed Survey123 reference links in the isolated Atlas MVP."""
from uuid import NAMESPACE_URL, uuid4, uuid5

from atlas_mvp_scope_admin import _admin


def _id(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 100 or value != value.strip():
        raise ValueError('Invalid asset ID')
    return value


def link_submission(client, database, token, submission_id, reference_id):
    """Record a reviewed association and its audit event in a single transaction."""
    submission_id, reference_id = _id(submission_id), _id(reference_id)
    if submission_id == reference_id:
        raise ValueError('Invalid reference')
    relationship_id = str(uuid5(NAMESPACE_URL, 'eep:survey-reference:' + submission_id))

    def transaction(session):
        actor, now = _admin(database, token, session)
        submission = database.assets.find_one({'id': submission_id, 'source_type': 'SURVEY123',
            'asset_type': {'$regex': '^substation$', '$options': 'i'}}, {'_id': 0, 'id': 1}, session=session)
        reference = database.assets.find_one({'id': reference_id, 'source_type': 'ADDIS_UNVERIFIED_REFERENCE',
            'asset_type': {'$regex': '^substation$', '$options': 'i'}}, {'_id': 0, 'id': 1}, session=session)
        if not submission or not reference:
            raise ValueError('Submission or reference not found')
        existing = database.asset_relationships.find_one({'_id': relationship_id}, session=session)
        if existing and (existing.get('relationship_type') != 'SURVEY_REFERENCE'
                         or existing.get('from_asset_guid') != submission_id):
            raise ValueError('Conflicting relationship')
        if existing and existing.get('to_asset_guid') == reference_id:
            return relationship_id
        database.asset_relationships.update_one({'_id': relationship_id}, {'$set': {
            'relationship_guid': relationship_id, 'from_asset_guid': submission_id,
            'to_asset_guid': reference_id, 'relationship_type': 'SURVEY_REFERENCE',
            'verification_status': 'UNVERIFIED', 'reviewed_by': actor, 'updated_at': now,
        }, '$setOnInsert': {'created_at': now}}, upsert=True, session=session)
        database.auth_security_events.insert_one({'_id': str(uuid4()), 'actor_id': actor,
            'event_type': 'SURVEY_REFERENCE_LINKED', 'target_id': submission_id,
            'reference_id': reference_id, 'previous_reference_id': existing.get('to_asset_guid') if existing else None,
            'created_at': now}, session=session)
        return relationship_id

    with client.start_session() as session:
        return session.with_transaction(transaction)


def list_submissions(client, database, token, *, limit=20, offset=0):
    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError('Invalid page')

    def transaction(session):
        _admin(database, token, session)
        query = {'source_type': 'SURVEY123', 'asset_type': {'$regex': '^substation$', '$options': 'i'}}
        total = database.assets.count_documents(query, session=session)
        items = list(database.assets.find(query, {'_id': 0, 'id': 1, 'asset_code': 1, 'substation': 1, 'status': 1}, session=session)
                     .sort([('created_at', -1), ('id', 1)]).skip(offset).limit(limit))
        for item in items:
            rid = str(uuid5(NAMESPACE_URL, 'eep:survey-reference:' + item['id']))
            relation = database.asset_relationships.find_one({'_id': rid, 'relationship_type': 'SURVEY_REFERENCE',
                'from_asset_guid': item['id']}, {'_id': 0, 'to_asset_guid': 1}, session=session)
            item['linked_reference_id'] = relation.get('to_asset_guid') if relation else None
        return {'items': items, 'total': total, 'limit': limit, 'offset': offset}

    with client.start_session() as session:
        return session.with_transaction(transaction)
