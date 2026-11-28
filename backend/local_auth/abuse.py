"""Prototype SQLite redemption limiter, not a deployment-ready edge control."""
import hashlib
import sqlite3
import time
from contextlib import closing
from pathlib import Path


def reserve_redemption(path: Path, action: str, token: str, *, now: int | None = None) -> bool:
    """Atomically reserve one attempt; fail closed when the shared store fails.

    Limits are deliberately global per action and per token. A public-facing
    deployment also needs trusted-source and distributed abuse controls.
    """
    if action not in {'activate', 'reset', 'admin_recovery'} or not token or len(token) > 200:
        return False
    timestamp = int(time.time()) if now is None else now
    digest = hashlib.sha256(token.encode('utf-8')).hexdigest()
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('DELETE FROM auth_redemption_attempts WHERE attempted_at<=?', (timestamp - 60,))
        total, per_token = db.execute('''SELECT COUNT(*), COALESCE(SUM(token_hash=?), 0)
            FROM auth_redemption_attempts WHERE action=?''', (digest, action)).fetchone()
        if total >= 30 or per_token >= 5:
            return False
        db.execute('INSERT INTO auth_redemption_attempts VALUES (?, ?, ?)', (action, digest, timestamp))
        return True
