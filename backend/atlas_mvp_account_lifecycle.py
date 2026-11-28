"""Test-only transactional support account lifecycle for Atlas."""
import secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from argon2 import PasswordHasher
from pymongo import ReturnDocument

from atlas_mvp_scope_admin import _admin
from atlas_mvp_sessions import _digest, _reserve_attempt


def _event(db, session, actor, user_id, action, now):
    db.auth_security_events.insert_one({'_id': str(uuid4()), 'actor_id': actor,
        'target_id': user_id, 'event_type': action, 'created_at': now}, session=session)


def _revoke(db, session, user_id, now):
    db.auth_sessions.update_many({'user_id': user_id, 'revoked': False}, {'$set': {'revoked': True}}, session=session)
    for collection in (db.auth_invitations, db.auth_password_resets):
        collection.update_many({'user_id': user_id, 'used_at': None}, {'$set': {'used_at': now}}, session=session)


def manage_support(client, db, token, user_id, action):
    if action not in ('deactivate', 'reinvite', 'reset') or not user_id or len(user_id) > 100:
        raise ValueError('Invalid account')
    issued = secrets.token_urlsafe(32) if action != 'deactivate' else None

    def transaction(session):
        actor, now = _admin(db, token, session)
        query = {'_id': user_id, 'role': 'IT_SUPPORT'}
        if action != 'deactivate':
            query['active'] = action == 'reset'
        changes = {'active': False} if action == 'deactivate' else {
            'password_hash': 'INVITATION_PENDING' if action == 'reinvite' else 'RESET_PENDING'}
        user = db.auth_users.find_one_and_update(query, {'$set': changes, '$inc': {'credential_version': 1}},
                                                return_document=ReturnDocument.AFTER, session=session)
        if not user:
            raise ValueError('Account unavailable')
        _revoke(db, session, user_id, now)
        if action == 'deactivate':
            grants = list(db.auth_scope_grants.find({'user_id': user_id}, {'scope_id': 1}, session=session))
            db.auth_scope_grants.delete_many({'user_id': user_id}, session=session)
            for grant in grants:
                db.auth_security_events.insert_one({'_id': str(uuid4()), 'actor_id': actor,
                    'target_id': user_id, 'scope_id': grant['scope_id'],
                    'event_type': 'SCOPE_REVOKED_ON_DEACTIVATION', 'created_at': now}, session=session)
        else:
            collection = db.auth_invitations if action == 'reinvite' else db.auth_password_resets
            collection.insert_one({'_id': _digest(issued), 'user_id': user_id,
                                   'expires_at': now + timedelta(hours=1), 'used_at': None}, session=session)
        _event(db, session, actor, user_id, {'deactivate': 'IT_SUPPORT_DEACTIVATED',
               'reinvite': 'IT_SUPPORT_INVITATION_REISSUED', 'reset': 'PASSWORD_RESET_ISSUED'}[action], now)
        return issued

    with client.start_session() as session:
        return session.with_transaction(transaction)


def accept_reset(client, db, token, password):
    if not token or len(token) > 200 or not 12 <= len(password) <= 1024:
        raise ValueError('Invalid reset')
    now = datetime.now(timezone.utc)
    if not _reserve_attempt(db, 'reset-global', 60, 50, now) or not _reserve_attempt(db, 'reset:' + _digest(token), 60, 5, now):
        raise ValueError('Invalid reset')
    password_hash = PasswordHasher().hash(password)

    def transaction(session):
        now = datetime.now(timezone.utc)
        reset = db.auth_password_resets.find_one_and_update(
            {'_id': _digest(token), 'used_at': None, 'expires_at': {'$gt': now}},
            {'$set': {'used_at': now}}, return_document=ReturnDocument.AFTER, session=session)
        if not reset:
            raise ValueError('Invalid reset')
        changed = db.auth_users.update_one(
            {'_id': reset['user_id'], 'role': 'IT_SUPPORT', 'active': True, 'password_hash': 'RESET_PENDING'},
            {'$set': {'password_hash': password_hash}, '$inc': {'credential_version': 1}}, session=session)
        if changed.modified_count != 1:
            raise ValueError('Invalid reset')
        db.auth_sessions.update_many({'user_id': reset['user_id'], 'revoked': False},
                                     {'$set': {'revoked': True}}, session=session)
        _event(db, session, 'RESET_TOKEN', reset['user_id'], 'PASSWORD_RESET_COMPLETED', now)

    with client.start_session() as session:
        session.with_transaction(transaction)
