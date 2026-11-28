"""Single-use support invitations for the isolated Atlas test service."""
import secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from argon2 import PasswordHasher
from pymongo import ReturnDocument

from atlas_mvp_scope_admin import _admin
from atlas_mvp_sessions import _digest, _reserve_attempt


def create_invitation(client, database, session_token, username):
    username = username.strip()
    if not username or len(username) > 254:
        raise ValueError('Invalid account')
    user_id, token = str(uuid4()), secrets.token_urlsafe(32)

    def transaction(session):
        actor, now = _admin(database, session_token, session)
        database.auth_users.insert_one({'_id': user_id, 'username': username,
            'username_key': username.casefold(), 'password_hash': 'INVITATION_PENDING',
            'role': 'IT_SUPPORT', 'active': False, 'credential_version': 1, 'created_at': now}, session=session)
        database.auth_invitations.insert_one({'_id': _digest(token), 'user_id': user_id,
            'expires_at': now + timedelta(hours=1), 'used_at': None}, session=session)
        database.auth_security_events.insert_one({'_id': str(uuid4()), 'actor_id': actor,
            'target_id': user_id, 'event_type': 'IT_SUPPORT_INVITED', 'created_at': now}, session=session)
        return user_id, token

    with client.start_session() as session:
        return session.with_transaction(transaction)


def accept_invitation(client, database, token, password):
    if not token or len(token) > 200 or not 12 <= len(password) <= 1024:
        raise ValueError('Invalid invitation')
    now = datetime.now(timezone.utc)
    if not _reserve_attempt(database, 'activate-global', 60, 50, now):
        raise ValueError('Invalid invitation')
    if not _reserve_attempt(database, 'activate:' + _digest(token), 60, 5, now):
        raise ValueError('Invalid invitation')
    password_hash = PasswordHasher().hash(password)

    def transaction(session):
        now = datetime.now(timezone.utc)
        invite = database.auth_invitations.find_one_and_update(
            {'_id': _digest(token), 'used_at': None, 'expires_at': {'$gt': now}},
            {'$set': {'used_at': now}}, return_document=ReturnDocument.AFTER, session=session)
        if not invite:
            raise ValueError('Invalid invitation')
        updated = database.auth_users.update_one(
            {'_id': invite['user_id'], 'role': 'IT_SUPPORT', 'active': False,
             'password_hash': 'INVITATION_PENDING'},
            {'$set': {'password_hash': password_hash, 'active': True}, '$inc': {'credential_version': 1}},
            session=session)
        if updated.modified_count != 1:
            raise ValueError('Invalid invitation')
        database.auth_security_events.insert_one({'_id': str(uuid4()), 'actor_id': invite['user_id'],
            'target_id': invite['user_id'], 'event_type': 'IT_SUPPORT_ACTIVATED', 'created_at': now}, session=session)

    with client.start_session() as session:
        session.with_transaction(transaction)
