# Administrator self-recovery prototype

An administrator can generate one recovery code while signed in by re-entering the current password. The code is shown once, must be kept securely outside the application, and expires after 90 days. Issuing another code invalidates the earlier one. Changing the password normally also invalidates the code.

If the administrator loses the password, possession of the code allows setting a new password once. All existing sessions are revoked. The audit identifies redemption as a recovery-code action; possession of the code does not establish the identity of its holder. A person who obtains the code can recover the account, so secure storage is essential. If both password and code are lost or the code has expired, this prototype does not provide another recovery method.

The isolated HTTP flow requires a trusted HTTPS origin, applies the prototype redemption limit and marks responses no-store. The database stores only a SHA-256 digest of the random code. The flow and its schema are not registered in the operational application. Prototype databases created before this change require a separately designed migration; do not run test initialization on an operational database.

Tests passed against temporary databases. Independent security review, abuse and concurrency testing, real HTTPS deployment testing, and EEP approval of the recovery policy remain necessary before operational use.
