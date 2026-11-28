"""Isolated local-account flows. Not registered with the operational app.

The schema and API are prototypes and are not migration scripts. They require
further security review, HTTP/CSRF integration and deployment design.
"""
import hashlib
import secrets
import sqlite3
import time
import uuid
from contextlib import closing
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_password_hasher = PasswordHasher()
_dummy_hash = _password_hasher.hash(secrets.token_urlsafe(32))
_LOGIN_LIMIT = 5
_LOGIN_WINDOW = 900
_LOGIN_GLOBAL_LIMIT = 50
_LOGIN_GLOBAL_WINDOW = 60

def _digest(token: str) -> str:
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def _event(db, actor, kind):
    db.execute('INSERT INTO auth_security_events VALUES (?, ?, ?, ?)',
               (str(uuid.uuid4()), actor, kind, str(int(time.time()))))


def initialize_test_flows(path: Path) -> None:
    """Initialize additional prototype tables in an isolated test store."""
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS auth_invitations (
            token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL,
            expires_at INTEGER NOT NULL, used_at INTEGER,
            FOREIGN KEY(user_id) REFERENCES auth_users(id)
        );
        CREATE TABLE IF NOT EXISTS auth_sessions (
            token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL,
            expires_at INTEGER NOT NULL, revoked INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(user_id) REFERENCES auth_users(id)
        );
        CREATE TABLE IF NOT EXISTS auth_login_attempts (
            attempt_id TEXT PRIMARY KEY, username_hash TEXT NOT NULL, attempted_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_auth_login_attempts
            ON auth_login_attempts(username_hash, attempted_at);
        CREATE TABLE IF NOT EXISTS auth_redemption_attempts (
            action TEXT NOT NULL, token_hash TEXT NOT NULL, attempted_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_auth_redemption_attempts
            ON auth_redemption_attempts(action, attempted_at, token_hash);
        CREATE TABLE IF NOT EXISTS auth_password_resets (
            token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL,
            expires_at INTEGER NOT NULL, used_at INTEGER,
            FOREIGN KEY(user_id) REFERENCES auth_users(id)
        );
        CREATE TABLE IF NOT EXISTS auth_admin_recovery (
            token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL,
            expires_at INTEGER NOT NULL, used_at INTEGER,
            FOREIGN KEY(user_id) REFERENCES auth_users(id)
        );
        CREATE TABLE IF NOT EXISTS auth_event_targets (
            id TEXT PRIMARY KEY, actor_id TEXT NOT NULL, target_id TEXT NOT NULL,
            event_type TEXT NOT NULL, created_at INTEGER NOT NULL
        );
        ''')


def _principal(db, session_token):
    return db.execute('''SELECT u.id, u.role FROM auth_sessions s
        JOIN auth_users u ON u.id=s.user_id
        WHERE s.token_hash=? AND s.revoked=0 AND s.expires_at>?
        AND u.active=1''', (_digest(session_token), int(time.time()))).fetchone()


def login(path: Path, username: str, password: str, lifetime: int = 3600, *, sample_no_account_limit: bool = False) -> str:
    """Issue a session, with a shared SQLite per-account failure limit."""
    if not 1 <= lifetime <= 3600:
        raise ValueError('Invalid session lifetime')
    username = username.strip()
    if len(username) > 254 or len(password) > 1024:
        raise ValueError('Invalid credentials')
    username_hash = _digest(('sample-preview:' if sample_no_account_limit else '') + username.casefold())
    token = None
    reserved_id = None
    row = None
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        now = int(time.time())
        db.execute('DELETE FROM auth_login_attempts WHERE attempted_at<=?', (now - _LOGIN_WINDOW,))
        attempts = db.execute('SELECT COUNT(*) FROM auth_login_attempts WHERE username_hash=?',
                              (username_hash,)).fetchone()[0]
        global_attempts = db.execute('SELECT COUNT(*) FROM auth_login_attempts WHERE attempted_at>?',
                                     (now - _LOGIN_GLOBAL_WINDOW,)).fetchone()[0]
        if (sample_no_account_limit or attempts < _LOGIN_LIMIT) and global_attempts < _LOGIN_GLOBAL_LIMIT:
            row = db.execute('SELECT id, password_hash FROM auth_users WHERE username=? AND active=1',
                             (username,)).fetchone()
            reserved_id = str(uuid.uuid4())
            db.execute('INSERT INTO auth_login_attempts VALUES (?, ?, ?)', (reserved_id, username_hash, now))
    if reserved_id is None:
        raise ValueError('Invalid credentials or temporarily unavailable')
    try:
        valid = _password_hasher.verify(row[1] if row else _dummy_hash, password) and bool(row)
    except (VerificationError, InvalidHashError):
        valid = False
    if not valid:
        # The presented username has not been verified. Do not attribute the
        # failure to a real user or store the submitted username or password.
        with closing(sqlite3.connect(path, timeout=15)) as db, db:
            _event(db, 'UNAUTHENTICATED', 'LOGIN_FAILED')
    if valid:
        with closing(sqlite3.connect(path, timeout=15)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            now = int(time.time())
            # Changes to the password or account status while hashing invalidate
            # this attempt. Reservations are never trusted beyond their window.
            current = db.execute('SELECT 1 FROM auth_users WHERE id=? AND password_hash=? AND active=1', row).fetchone()
            reservation = db.execute('SELECT 1 FROM auth_login_attempts WHERE attempt_id=? AND username_hash=? AND attempted_at>?',
                                     (reserved_id, username_hash, now - _LOGIN_WINDOW)).fetchone()
            if not current or not reservation:
                raise ValueError('Invalid credentials or temporarily unavailable')
            db.execute('DELETE FROM auth_login_attempts WHERE attempt_id=?', (reserved_id,))
            token = secrets.token_urlsafe(32)
            db.execute('INSERT INTO auth_sessions VALUES (?, ?, ?, 0)',
                       (_digest(token), row[0], now + lifetime))
            _event(db, row[0], 'LOGIN')
    if token is None:
        raise ValueError('Invalid credentials or temporarily unavailable')
    return token


def create_invitation(path: Path, session_token: str, username: str, lifetime: int = 3600):
    username = username.strip()
    if not username or len(username) > 254 or not 1 <= lifetime <= 86400:
        raise ValueError('Invalid invitation details')
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        principal = _principal(db, session_token)
        if not principal or principal[1] != 'ADMIN':
            raise PermissionError('Administrator access required')
        user_id, token = str(uuid.uuid4()), secrets.token_urlsafe(32)
        db.execute('INSERT INTO auth_users VALUES (?, ?, ?, ?, ?, ?)',
                   (user_id, username, 'INVITATION_PENDING', 'IT_SUPPORT', 0, str(int(time.time()))))
        db.execute('INSERT INTO auth_invitations VALUES (?, ?, ?, NULL)',
                   (_digest(token), user_id, int(time.time()) + lifetime))
        _event(db, principal[0], 'IT_SUPPORT_INVITED')
        _target_event(db, principal[0], user_id, 'IT_SUPPORT_INVITED')
        return user_id, token


def accept_invitation(path: Path, token: str, password: str):
    if not 12 <= len(password) <= 1024:
        raise ValueError('Password must contain between 12 and 1024 characters')
    if not token or len(token) > 200:
        raise ValueError('Invalid or expired invitation')
    # Reject invalid tokens before expensive hashing. The transactional check
    # below remains authoritative when two requests race.
    with closing(sqlite3.connect(path, timeout=15)) as db:
        candidate = db.execute('''SELECT 1 FROM auth_invitations i JOIN auth_users u ON u.id=i.user_id
            WHERE i.token_hash=? AND i.used_at IS NULL AND i.expires_at>?
            AND u.role='IT_SUPPORT' AND u.active=0''', (_digest(token), int(time.time()))).fetchone()
    if not candidate:
        raise ValueError('Invalid or expired invitation')
    password_hash = _password_hasher.hash(password)
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        now = int(time.time())
        row = db.execute('''SELECT i.user_id FROM auth_invitations i
            JOIN auth_users u ON u.id=i.user_id
            WHERE i.token_hash=? AND i.used_at IS NULL AND i.expires_at>?
            AND u.role='IT_SUPPORT' AND u.active=0''', (_digest(token), now)).fetchone()
        if not row:
            raise ValueError('Invalid or expired invitation')
        db.execute('UPDATE auth_users SET password_hash=?, active=1 WHERE id=?', (password_hash, row[0]))
        db.execute('UPDATE auth_invitations SET used_at=? WHERE token_hash=?', (now, _digest(token)))
        _event(db, 'INVITATION_TOKEN', 'INVITATION_ACCEPTED')
        _target_event(db, 'INVITATION_TOKEN', row[0], 'INVITATION_ACCEPTED')


def logout(path: Path, session_token: str):
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        principal = _principal(db, session_token)
        if not principal:
            raise PermissionError('Invalid session')
        db.execute('UPDATE auth_sessions SET revoked=1 WHERE token_hash=?', (_digest(session_token),))
        _event(db, principal[0], 'LOGOUT')


def change_password(path: Path, session_token: str, current_password: str, new_password: str):
    """Change one's password after reauthentication, revoking all sessions."""
    if not 12 <= len(new_password) <= 1024:
        raise ValueError('Password must contain between 12 and 1024 characters')
    with closing(sqlite3.connect(path, timeout=15)) as db:
        principal = _principal(db, session_token)
        if not principal:
            raise PermissionError('Invalid session')
        row = db.execute('SELECT username FROM auth_users WHERE id=?', (principal[0],)).fetchone()
    # Reuse login's rate limiting and account/hash recheck for reauthentication.
    verification_token = login(path, row[0], current_password)
    try:
        new_hash = _password_hasher.hash(new_password)
        with closing(sqlite3.connect(path, timeout=15)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            original = _principal(db, session_token)
            verified = _principal(db, verification_token)
            if not original or not verified or original[0] != verified[0]:
                raise PermissionError('Session expired or account changed')
            db.execute('UPDATE auth_users SET password_hash=? WHERE id=?', (new_hash, original[0]))
            db.execute('UPDATE auth_sessions SET revoked=1 WHERE user_id=?', (original[0],))
            db.execute('UPDATE auth_password_resets SET used_at=? WHERE user_id=? AND used_at IS NULL',
                       (int(time.time()), original[0]))
            db.execute('UPDATE auth_admin_recovery SET used_at=? WHERE user_id=? AND used_at IS NULL',
                       (int(time.time()), original[0]))
            _target_event(db, original[0], original[0], 'PASSWORD_CHANGED')
    finally:
        # The short-lived reauthentication session must not outlive this flow,
        # even if the password update fails.
        with closing(sqlite3.connect(path, timeout=15)) as db, db:
            db.execute('UPDATE auth_sessions SET revoked=1 WHERE token_hash=?', (_digest(verification_token),))


def issue_admin_recovery(path: Path, session_token: str, current_password: str):
    """Issue one offline recovery code after authenticated re-verification."""
    with closing(sqlite3.connect(path, timeout=15)) as db:
        principal = _principal(db, session_token)
        if not principal or principal[1] != 'ADMIN':
            raise PermissionError('Administrator access required')
        row = db.execute('SELECT username FROM auth_users WHERE id=?', (principal[0],)).fetchone()
    verification = login(path, row[0], current_password)
    try:
        with closing(sqlite3.connect(path, timeout=15)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            original, verified = _principal(db, session_token), _principal(db, verification)
            if not original or not verified or original[0] != verified[0] or original[1] != 'ADMIN':
                raise PermissionError('Session expired or account changed')
            now = int(time.time())
            db.execute('UPDATE auth_admin_recovery SET used_at=? WHERE user_id=? AND used_at IS NULL', (now, original[0]))
            token = secrets.token_urlsafe(32)
            expires_at = now + 90 * 86400
            db.execute('INSERT INTO auth_admin_recovery VALUES (?, ?, ?, NULL)',
                       (_digest(token), original[0], expires_at))
            _target_event(db, original[0], original[0], 'ADMIN_RECOVERY_CODE_ISSUED')
            return token, expires_at
    finally:
        with closing(sqlite3.connect(path, timeout=15)) as db, db:
            db.execute('UPDATE auth_sessions SET revoked=1 WHERE token_hash=?', (_digest(verification),))


def redeem_admin_recovery(path: Path, token: str, password: str):
    """Redeem one unexpired code and revoke every existing session."""
    if not token or len(token) > 200 or not 12 <= len(password) <= 1024:
        raise ValueError('Invalid recovery request')
    with closing(sqlite3.connect(path, timeout=15)) as db:
        candidate = db.execute('''SELECT 1 FROM auth_admin_recovery r JOIN auth_users u ON u.id=r.user_id
            WHERE r.token_hash=? AND r.used_at IS NULL AND r.expires_at>?
            AND u.active=1 AND u.role='ADMIN' ''', (_digest(token), int(time.time()))).fetchone()
    if not candidate:
        raise ValueError('Invalid or expired recovery code')
    new_hash = _password_hasher.hash(password)
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        now = int(time.time())
        row = db.execute('''SELECT r.user_id FROM auth_admin_recovery r JOIN auth_users u ON u.id=r.user_id
            WHERE r.token_hash=? AND r.used_at IS NULL AND r.expires_at>?
            AND u.active=1 AND u.role='ADMIN' ''', (_digest(token), now)).fetchone()
        if not row:
            raise ValueError('Invalid or expired recovery code')
        db.execute('UPDATE auth_users SET password_hash=? WHERE id=?', (new_hash, row[0]))
        db.execute('UPDATE auth_sessions SET revoked=1 WHERE user_id=?', (row[0],))
        db.execute('UPDATE auth_admin_recovery SET used_at=? WHERE user_id=? AND used_at IS NULL', (now, row[0]))
        _target_event(db, 'RECOVERY_CODE', row[0], 'ADMIN_PASSWORD_RECOVERED')


def deactivate_support(path: Path, session_token: str, user_id: str):
    """Deactivate an IT support account and revoke its sessions and invitations."""
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        principal = _principal(db, session_token)
        if not principal or principal[1] != 'ADMIN':
            raise PermissionError('Administrator access required')
        row = db.execute("SELECT id FROM auth_users WHERE id=? AND role='IT_SUPPORT'", (user_id,)).fetchone()
        if not row:
            raise ValueError('IT support account not found')
        db.execute('UPDATE auth_users SET active=0 WHERE id=?', (user_id,))
        db.execute('UPDATE auth_sessions SET revoked=1 WHERE user_id=?', (user_id,))
        db.execute('UPDATE auth_invitations SET used_at=? WHERE user_id=? AND used_at IS NULL',
                   (int(time.time()), user_id))
        db.execute('UPDATE auth_password_resets SET used_at=? WHERE user_id=? AND used_at IS NULL',
                   (int(time.time()), user_id))
        # If scoped access is installed, remove grants atomically so that a
        # future reactivation cannot silently restore previous access.
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='auth_scope_grants'").fetchone():
            scopes = db.execute('SELECT scope_id FROM auth_scope_grants WHERE user_id=?', (user_id,)).fetchall()
            for (scope_id,) in scopes:
                db.execute('INSERT INTO auth_scope_audit VALUES (?, ?, ?, ?, ?, ?)',
                           (str(uuid.uuid4()), principal[0], 'SCOPE_REVOKED_ON_DEACTIVATION',
                            scope_id, user_id, int(time.time())))
            db.execute('DELETE FROM auth_scope_grants WHERE user_id=?', (user_id,))
        _event(db, principal[0], 'IT_SUPPORT_DEACTIVATED')
        _target_event(db, principal[0], user_id, 'IT_SUPPORT_DEACTIVATED')


def _target_event(db, actor_id, target_id, event_type):
    db.execute('INSERT INTO auth_event_targets VALUES (?, ?, ?, ?, ?)',
               (str(uuid.uuid4()), actor_id, target_id, event_type, int(time.time())))


def reissue_support_invitation(path: Path, session_token: str, user_id: str, lifetime: int = 3600) -> str:
    """Invite an inactive IT support user to set a new password before activation."""
    if not 1 <= lifetime <= 86400:
        raise ValueError('Invalid invitation lifetime')
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        principal = _principal(db, session_token)
        if not principal or principal[1] != 'ADMIN':
            raise PermissionError('Administrator access required')
        row = db.execute("SELECT id FROM auth_users WHERE id=? AND role='IT_SUPPORT' AND active=0", (user_id,)).fetchone()
        if not row:
            raise ValueError('Inactive IT support account not found')
        now = int(time.time())
        db.execute('UPDATE auth_invitations SET used_at=? WHERE user_id=? AND used_at IS NULL', (now, user_id))
        db.execute('UPDATE auth_password_resets SET used_at=? WHERE user_id=? AND used_at IS NULL', (now, user_id))
        db.execute('UPDATE auth_sessions SET revoked=1 WHERE user_id=?', (user_id,))
        db.execute("UPDATE auth_users SET password_hash='INVITATION_PENDING' WHERE id=?", (user_id,))
        token = secrets.token_urlsafe(32)
        db.execute('INSERT INTO auth_invitations VALUES (?, ?, ?, NULL)', (_digest(token), user_id, now + lifetime))
        _target_event(db, principal[0], user_id, 'IT_SUPPORT_INVITATION_REISSUED')
        return token


def issue_support_reset(path: Path, session_token: str, user_id: str, lifetime: int = 3600) -> str:
    """Issue an administrator-mediated reset for an active IT support account."""
    if not 1 <= lifetime <= 3600:
        raise ValueError('Invalid reset lifetime')
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        principal = _principal(db, session_token)
        if not principal or principal[1] != 'ADMIN':
            raise PermissionError('Administrator access required')
        row = db.execute("SELECT id FROM auth_users WHERE id=? AND role='IT_SUPPORT' AND active=1", (user_id,)).fetchone()
        if not row:
            raise ValueError('Active IT support account not found')
        now = int(time.time())
        db.execute('UPDATE auth_password_resets SET used_at=? WHERE user_id=? AND used_at IS NULL', (now, user_id))
        db.execute('UPDATE auth_sessions SET revoked=1 WHERE user_id=?', (user_id,))
        db.execute("UPDATE auth_users SET password_hash='RESET_PENDING' WHERE id=?", (user_id,))
        token = secrets.token_urlsafe(32)
        db.execute('INSERT INTO auth_password_resets VALUES (?, ?, ?, NULL)', (_digest(token), user_id, now + lifetime))
        _target_event(db, principal[0], user_id, 'PASSWORD_RESET_ISSUED')
        return token


def accept_support_reset(path: Path, token: str, password: str):
    if not 12 <= len(password) <= 1024:
        raise ValueError('Password must contain between 12 and 1024 characters')
    if not token or len(token) > 200:
        raise ValueError('Invalid or expired reset')
    with closing(sqlite3.connect(path, timeout=15)) as db:
        candidate = db.execute('''SELECT 1 FROM auth_password_resets r JOIN auth_users u ON u.id=r.user_id
            WHERE r.token_hash=? AND r.used_at IS NULL AND r.expires_at>?
            AND u.active=1 AND u.role='IT_SUPPORT' ''', (_digest(token), int(time.time()))).fetchone()
    if not candidate:
        raise ValueError('Invalid or expired reset')
    password_hash = _password_hasher.hash(password)
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        now = int(time.time())
        row = db.execute('''SELECT r.user_id FROM auth_password_resets r
            JOIN auth_users u ON u.id=r.user_id WHERE r.token_hash=?
            AND r.used_at IS NULL AND r.expires_at>? AND u.active=1 AND u.role='IT_SUPPORT' ''',
                         (_digest(token), now)).fetchone()
        if not row:
            raise ValueError('Invalid or expired reset')
        db.execute('UPDATE auth_users SET password_hash=? WHERE id=?', (password_hash, row[0]))
        db.execute('UPDATE auth_password_resets SET used_at=? WHERE token_hash=?', (now, _digest(token)))
        db.execute('UPDATE auth_sessions SET revoked=1 WHERE user_id=?', (row[0],))
        _target_event(db, 'RESET_TOKEN', row[0], 'PASSWORD_RESET_COMPLETED')
