"""Unwired Atlas session prototype for synthetic tests, not production use.

The HTTP boundary, recovery, audit review, and distributed abuse protections
must be completed before integration into any application.
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from pymongo import ReturnDocument

_hasher = PasswordHasher()
_dummy_hash = _hasher.hash(secrets.token_urlsafe(32))


def _digest(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def _reserve_attempt(database, bucket, window_seconds, limit, now):
    window = int(now.timestamp()) // window_seconds
    result = database.auth_rate_limits.find_one_and_update(
        {'_id': f'{bucket}:{window}'},
        {'$inc': {'count': 1}, '$setOnInsert': {'expires_at': now + timedelta(seconds=window_seconds * 2)}},
        upsert=True, return_document=ReturnDocument.AFTER)
    return result['count'] <= limit


def login(client, database, username, password, *, sample_no_account_limit=False):
    """Verify a test account and create a hashed, one-hour session."""
    username = username.strip()
    if not username or len(username) > 254 or not password or len(password) > 1024:
        raise ValueError('Invalid credentials')
    now = datetime.now(timezone.utc)
    if not _reserve_attempt(database, 'global', 60, 50, now):
        raise ValueError('Invalid credentials or temporarily unavailable')
    if not sample_no_account_limit and not _reserve_attempt(database, 'user:' + _digest(username.casefold()), 900, 5, now):
        raise ValueError('Invalid credentials or temporarily unavailable')
    user = database.auth_users.find_one({'username_key': username.casefold(), 'active': True})
    try:
        valid = _hasher.verify(user['password_hash'] if user else _dummy_hash, password) and bool(user)
    except (VerificationError, InvalidHashError):
        valid = False
    if not valid:
        raise ValueError('Invalid credentials or temporarily unavailable')
    if user.get('role') not in {'ADMIN', 'IT_SUPPORT'} or not isinstance(user.get('credential_version'), int):
        raise ValueError('Invalid credentials or temporarily unavailable')
    token = secrets.token_urlsafe(32)
    token_hash = _digest(token)

    def transaction(session):
        current = database.auth_users.find_one({'_id': user['_id'], 'active': True,
            'password_hash': user['password_hash'], 'credential_version': user['credential_version']}, session=session)
        if not current:
            raise ValueError('Invalid credentials or temporarily unavailable')
        database.auth_sessions.insert_one({'_id': token_hash, 'user_id': user['_id'],
            'credential_version': user['credential_version'], 'expires_at': now + timedelta(hours=1),
            'revoked': False}, session=session)
        database.auth_security_events.insert_one({'_id': str(uuid4()), 'actor_id': user['_id'],
            'event_type': 'LOGIN', 'created_at': now}, session=session)
    with client.start_session() as session:
        session.with_transaction(transaction)
    return token


def principal(database, token):
    if not token or len(token) > 200:
        return None
    current = database.auth_sessions.find_one({'_id': _digest(token), 'revoked': False,
                                               'expires_at': {'$gt': datetime.now(timezone.utc)}})
    if not current:
        return None
    user = database.auth_users.find_one({'_id': current['user_id'], 'active': True,
                                         'credential_version': current['credential_version']})
    if not user or user.get('role') not in {'ADMIN', 'IT_SUPPORT'}:
        return None
    return user['_id'], user['role']


def logout(database, token):
    if not token or len(token) > 200:
        return False
    result = database.auth_sessions.update_one({'_id': _digest(token), 'revoked': False}, {'$set': {'revoked': True}})
    return result.modified_count == 1
