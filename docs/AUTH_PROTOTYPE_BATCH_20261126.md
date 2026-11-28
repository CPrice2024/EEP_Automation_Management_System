# Authentication prototype batch

The prototype remains disconnected from the operational application and must not be used as production security.

- Added an interactive command for creating an initial administrator in a **new isolated prototype database**. From the backend directory with the prototype dependencies installed, run `python -m local_auth.bootstrap_cli --database <new-test-database-path> --username <name>`. Passwords are entered without echo. Existing paths are rejected, not migrated or replaced. An incomplete new file may remain if initialization fails; inspect it rather than using it.
- Invitation and password-reset redemption reject nonexistent, used or expired tokens before password hashing. Their transaction still rechecks the token for concurrent use. This does not replace global or per-token rate limiting.
- Invitation issuance records the authenticated administrator and target. Invitation acceptance and password-reset completion record token-authorized actors rather than claiming token possession verifies the person's identity. This is not a complete audit solution.
- All 37 backend unit tests passed with isolated temporary databases, including the bootstrap, invalid-token, concurrency and audit tests. Test dependencies were supplied separately from the operational environment.

Still required: shared abuse controls and load testing; administrator recovery and identity verification procedures; comprehensive audit retention and integrity; route and object-level authorization; review of existing GET side effects, startup and background sync; migration and backup rehearsal; integration, security and user acceptance testing. The running app remains unauthenticated.
