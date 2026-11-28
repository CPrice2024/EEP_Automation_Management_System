# Isolated login concurrency change

The local-account prototype now reserves a login attempt in a short SQLite transaction, verifies the password outside that transaction, then checks the account, password hash and reservation again before creating a session. This prevents a disabled account or changed password from receiving a session during verification. Failed attempts remain counted within the time window. Successful concurrent requests can temporarily consume the attempt limit while hashing; production availability and abuse policies still need review.

The prototype test schema now gives each attempt a unique ID. This is a prototype schema change only, not a migration. Existing prototype databases created by earlier versions are not automatically upgraded; do not run test initialization on operational data.

All 43 backend unit tests passed against new temporary databases, including a concurrency test confirming another connection can disable the account while verification is in progress and no session is issued afterward. The test is not a production load or independent security review.

The authentication prototype remains disconnected from the operational application. Shared distributed abuse controls, complete authorization and auditing, account recovery, migration and integration remain unfinished.
