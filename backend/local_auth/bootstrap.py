"""First-administrator prototype. Call only with an isolated test database.

This module is not wired into the application and is not a complete
authentication system. Schema initialization must not run on operational data.
"""
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from argon2 import PasswordHasher


def initialize_test_store(path: Path) -> None:
    """Create prototype tables in an explicitly supplied isolated database."""
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript('''
            CREATE TABLE IF NOT EXISTS auth_users (
                id TEXT PRIMARY KEY,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('ADMIN', 'IT_SUPPORT')),
                active INTEGER NOT NULL CHECK(active IN (0, 1)),
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS auth_security_events (
                id TEXT PRIMARY KEY,
                actor_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
        ''')


def bootstrap_admin(path: Path, username: str, password: str) -> str:
    """Create one initial administrator, rejecting subsequent bootstrap attempts."""
    username = username.strip()
    if not username or len(username) > 254:
        raise ValueError('A username of at most 254 characters is required')
    if len(password) < 12 or len(password) > 1024:
        raise ValueError('Password must contain between 12 and 1024 characters')
    password_hash = PasswordHasher().hash(password)
    user_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute("SELECT 1 FROM auth_users WHERE role='ADMIN' LIMIT 1").fetchone():
            raise ValueError('Administrator bootstrap has already been completed')
        db.execute('INSERT INTO auth_users VALUES (?, ?, ?, ?, ?, ?)',
                   (user_id, username, password_hash, 'ADMIN', 1, created_at))
        db.execute('INSERT INTO auth_security_events VALUES (?, ?, ?, ?)',
                   (str(uuid.uuid4()), user_id, 'ADMIN_BOOTSTRAPPED', created_at))
    return user_id
