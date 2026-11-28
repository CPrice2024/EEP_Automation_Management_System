"""Unwired Atlas account-storage building block for isolated MVP tests.

This is not a complete login service: HTTP authorization, throttling, recovery,
and security review are still required before it can be used by an app.
"""
from datetime import datetime, timezone
from uuid import uuid4

from argon2 import PasswordHasher
from pymongo import ReturnDocument
from atlas_mvp_sessions import _digest, login, logout, principal


def create_support_account(client, database, session_token, username, password):
    """Create an account and its audit event atomically in a Mongo transaction.

    The token, session expiry, credential version, active account and role are
    checked inside the transaction. HTTP origin and CSRF checks are separate.
    """
    username = username.strip()
    if not username or len(username) > 254 or not 12 <= len(password) <= 1024:
        raise ValueError('Invalid account details')
    if not session_token or len(session_token) > 200:
        raise PermissionError('Administrator access required')
    password_hash = PasswordHasher().hash(password)
    user_id = str(uuid4())
    timestamp = datetime.now(timezone.utc)

    def transaction(session):
        now = datetime.now(timezone.utc)
        authenticated = database.auth_sessions.find_one_and_update(
            {'_id': _digest(session_token), 'revoked': False, 'expires_at': {'$gt': now}},
            {'$set': {'last_authorized_at': now}}, return_document=ReturnDocument.AFTER, session=session)
        if not authenticated:
            raise PermissionError('Administrator access required')
        principal = database.auth_users.find_one_and_update(
            {'_id': authenticated['user_id'], 'role': 'ADMIN', 'active': True,
             'credential_version': authenticated['credential_version']},
            {'$set': {'last_authorized_at': now}}, return_document=ReturnDocument.AFTER, session=session)
        if principal is None:
            raise PermissionError('Administrator access required')
        actor_id = principal['_id']
        database.auth_users.insert_one({
            '_id': user_id, 'username': username, 'username_key': username.casefold(),
            'password_hash': password_hash, 'role': 'IT_SUPPORT', 'active': True,
            'credential_version': 1, 'created_at': timestamp,
        }, session=session)
        database.auth_security_events.insert_one({
            '_id': str(uuid4()), 'actor_id': actor_id, 'target_id': user_id,
            'event_type': 'IT_SUPPORT_CREATED', 'created_at': timestamp,
        }, session=session)
        return user_id

    with client.start_session() as session:
        return session.with_transaction(transaction)


def change_password(client, database, session_token, current_password, new_password):
    """Change an authenticated test user's password and invalidate sessions.

    Reauthentication uses the existing login limiter. The database transaction
    rechecks both sessions and the credential version before changing anything.
    """
    if not 12 <= len(new_password) <= 1024:
        raise ValueError('Invalid password')
    current = principal(database, session_token)
    if not current:
        raise PermissionError('Authentication required')
    user = database.auth_users.find_one({'_id':current[0], 'active':True}, {'username':1})
    if not user or not user.get('username'):
        raise PermissionError('Authentication required')
    verification = login(client, database, user['username'], current_password)
    try:
        password_hash = PasswordHasher().hash(new_password)
        def transaction(session):
            now = datetime.now(timezone.utc)
            original = database.auth_sessions.find_one_and_update(
                {'_id':_digest(session_token), 'revoked':False, 'expires_at':{'$gt':now}},
                {'$set':{'last_authorized_at':now}}, return_document=ReturnDocument.AFTER, session=session)
            verified = database.auth_sessions.find_one_and_update(
                {'_id':_digest(verification), 'revoked':False, 'expires_at':{'$gt':now}},
                {'$set':{'last_authorized_at':now}}, return_document=ReturnDocument.AFTER, session=session)
            if not original or not verified or original['user_id'] != verified['user_id'] or original['credential_version'] != verified['credential_version']:
                raise PermissionError('Authentication required')
            changed = database.auth_users.update_one(
                {'_id':original['user_id'], 'active':True, 'credential_version':original['credential_version']},
                {'$set':{'password_hash':password_hash}, '$inc':{'credential_version':1}}, session=session)
            if changed.modified_count != 1:
                raise PermissionError('Authentication required')
            database.auth_sessions.update_many({'user_id':original['user_id'], 'revoked':False},
                                               {'$set':{'revoked':True}}, session=session)
            database.auth_security_events.insert_one({'_id':str(uuid4()), 'actor_id':original['user_id'],
                'target_id':original['user_id'], 'event_type':'PASSWORD_CHANGED', 'created_at':now}, session=session)
        with client.start_session() as session:
            session.with_transaction(transaction)
    finally:
        logout(database, verification)


def admin_reset_support_password(client, database, session_token, target_id, new_password):
    """Reset an active support account and revoke its credentials atomically."""
    if not 12 <= len(new_password) <= 1024:
        raise ValueError('Invalid password')
    if not session_token or len(session_token) > 200:
        raise PermissionError('Administrator access required')
    password_hash = PasswordHasher().hash(new_password)

    def transaction(session):
        now = datetime.now(timezone.utc)
        authenticated = database.auth_sessions.find_one_and_update(
            {'_id': _digest(session_token), 'revoked': False, 'expires_at': {'$gt': now}},
            {'$set': {'last_authorized_at': now}}, return_document=ReturnDocument.AFTER, session=session)
        if not authenticated:
            raise PermissionError('Administrator access required')
        admin = database.auth_users.find_one_and_update(
            {'_id': authenticated['user_id'], 'role': 'ADMIN', 'active': True,
             'credential_version': authenticated['credential_version']},
            {'$set': {'last_authorized_at': now}}, return_document=ReturnDocument.AFTER, session=session)
        if not admin:
            raise PermissionError('Administrator access required')
        changed = database.auth_users.update_one(
            {'_id': target_id, 'role': 'IT_SUPPORT', 'active': True},
            {'$set': {'password_hash': password_hash}, '$inc': {'credential_version': 1}}, session=session)
        if changed.modified_count != 1:
            raise ValueError('Active IT Support account required')
        database.auth_sessions.update_many(
            {'user_id': target_id, 'revoked': False}, {'$set': {'revoked': True}}, session=session)
        for collection in (database.auth_password_resets, database.auth_invitations):
            collection.update_many({'user_id': target_id, 'used_at': None},
                                   {'$set': {'used_at': now}}, session=session)
        database.auth_security_events.insert_one({
            '_id': str(uuid4()), 'actor_id': admin['_id'], 'target_id': target_id,
            'event_type': 'IT_SUPPORT_PASSWORD_RESET', 'created_at': now,
        }, session=session)

    with client.start_session() as session:
        session.with_transaction(transaction)
