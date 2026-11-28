"""Single-use administrator recovery for isolated Atlas tests."""
import secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from argon2 import PasswordHasher
from pymongo import ReturnDocument

from atlas_mvp_scope_admin import _admin
from atlas_mvp_sessions import _digest, _reserve_attempt, login, logout, principal


def issue_recovery(client, db, token, current_password):
    current = principal(db, token)
    if not current or current[1] != 'ADMIN':
        raise PermissionError('Administrator access required')
    user = db.auth_users.find_one({'_id': current[0], 'active': True, 'role': 'ADMIN'}, {'username': 1})
    if not user or not user.get('username'):
        raise PermissionError('Administrator access required')
    verification = login(client, db, user['username'], current_password)
    recovery = secrets.token_urlsafe(32)
    try:
        def transaction(session):
            actor, now = _admin(db, token, session)
            verified = db.auth_sessions.find_one_and_update(
                {'_id': _digest(verification), 'user_id': actor, 'revoked': False, 'expires_at': {'$gt': now}},
                {'$set': {'last_authorized_at': now}}, return_document=ReturnDocument.AFTER, session=session)
            current_user = db.auth_users.find_one({'_id': actor, 'role': 'ADMIN', 'active': True,
                                                   'credential_version': verified['credential_version']}, session=session) if verified else None
            if not current_user:
                raise PermissionError('Administrator access required')
            db.auth_admin_recovery.update_many({'user_id': actor, 'used_at': None}, {'$set': {'used_at': now}}, session=session)
            expires = now + timedelta(hours=1)
            db.auth_admin_recovery.insert_one({'_id': _digest(recovery), 'user_id': actor,
                                               'expires_at': expires, 'used_at': None}, session=session)
            db.auth_security_events.insert_one({'_id': str(uuid4()), 'actor_id': actor, 'target_id': actor,
                'event_type': 'ADMIN_RECOVERY_ISSUED', 'created_at': now}, session=session)
            return recovery, int(expires.timestamp())
        with client.start_session() as session:
            return session.with_transaction(transaction)
    finally:
        logout(db, verification)


def redeem_recovery(client, db, token, password):
    if not token or len(token) > 200 or not 12 <= len(password) <= 1024:
        raise ValueError('Invalid recovery')
    now = datetime.now(timezone.utc)
    if not _reserve_attempt(db, 'recovery-global', 60, 50, now) or not _reserve_attempt(db, 'recovery:' + _digest(token), 60, 5, now):
        raise ValueError('Invalid recovery')
    password_hash = PasswordHasher().hash(password)
    def transaction(session):
        now = datetime.now(timezone.utc)
        recovery = db.auth_admin_recovery.find_one_and_update(
            {'_id': _digest(token), 'used_at': None, 'expires_at': {'$gt': now}},
            {'$set': {'used_at': now}}, return_document=ReturnDocument.AFTER, session=session)
        if not recovery:
            raise ValueError('Invalid recovery')
        user_id = recovery['user_id']
        changed = db.auth_users.update_one({'_id': user_id, 'role': 'ADMIN', 'active': True},
            {'$set': {'password_hash': password_hash}, '$inc': {'credential_version': 1}}, session=session)
        if changed.modified_count != 1:
            raise ValueError('Invalid recovery')
        db.auth_sessions.update_many({'user_id': user_id, 'revoked': False}, {'$set': {'revoked': True}}, session=session)
        db.auth_admin_recovery.update_many({'user_id': user_id, 'used_at': None}, {'$set': {'used_at': now}}, session=session)
        db.auth_security_events.insert_one({'_id': str(uuid4()), 'actor_id': 'RECOVERY_CODE', 'target_id': user_id,
            'event_type': 'ADMIN_PASSWORD_RECOVERED', 'created_at': now}, session=session)
    with client.start_session() as session:
        session.with_transaction(transaction)
