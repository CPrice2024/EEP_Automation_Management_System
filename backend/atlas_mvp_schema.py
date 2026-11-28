"""Index specification for an isolated Atlas MVP authentication store.

Explicit test setup only: importing this module does not connect or write.
The application does not yet use these collections.
"""


def create_test_indexes(database):
    """Create indexes in a caller-selected test database; never called at startup."""
    database.auth_users.create_index('username_key', unique=True, name='username_key_unique')
    database.auth_sessions.create_index('expires_at', expireAfterSeconds=0, name='sessions_expire')
    database.auth_rate_limits.create_index('expires_at', expireAfterSeconds=0, name='rate_limits_expire')
    database.auth_invitations.create_index('expires_at', expireAfterSeconds=0, name='invitations_expire')
    database.auth_password_resets.create_index('expires_at', expireAfterSeconds=0, name='resets_expire')
    database.auth_admin_recovery.create_index('expires_at', expireAfterSeconds=0, name='recovery_expire')
    database.auth_scope_grants.create_index([('user_id', 1), ('scope_id', 1)], unique=True, name='scope_grant_unique')
    database.auth_case_scopes.create_index([('case_id', 1), ('scope_id', 1)], unique=True, name='case_scope_unique')
    database.auth_staff_scopes.create_index([('staff_id', 1), ('scope_id', 1)], unique=True, name='staff_scope_unique')


def is_unexpired(expires_at, now):
    """TTL cleanup is asynchronous; callers must validate expiry on every use."""
    return expires_at is not None and expires_at > now
