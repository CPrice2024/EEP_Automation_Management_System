# Stage 1 security review packet

Status: prototype implemented and tested in isolation; **not approved for operational use**. The production application does not mount this router and remains unauthenticated.

The prototype includes local administrator bootstrap, Argon2 password hashing, expiring sessions, IT Support invitation/reset/deactivation/reactivation, administrator recovery code, origin/CSRF checks and limited audit and abuse controls. Authentication validation responses are generic to avoid reflecting submitted passwords or recovery codes. All 54 backend unit tests passed against temporary databases on this workspace.

An independent reviewer should examine at least:

1. Recovery-code bearer risk, secure storage, expiry and the procedure for loss of both password and code.
2. Abuse controls across clients and hosts, rate-limit denial of service, lockout recovery and load testing. Current SQLite global limits are prototype controls, not a distributed production design.
3. Audit completeness, attribution, integrity, retention, access and protection from tampering; prototype events are split across tables and do not cover every denied request.
4. Password/session lifecycle, secure browser cookie behavior, CSRF, origin and reverse-proxy/HTTPS deployment configuration, log redaction, dependency vulnerability scanning and package locking.
5. Threat modeling and independent security testing of all routes, race conditions and failure modes, plus recovery and backup procedures.

Stage 1 cannot be signed off solely from unit tests. Integration also requires approved role/object scope and engineering authority policies, a reviewed versioned migration, verified backups, and explicit approval before an operational database change.
