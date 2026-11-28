# Local authentication prototype review

The local-account code is isolated and must not be mounted in the operational application. It is not a completed security implementation.

Tests cover administrator bootstrap, role restriction on invitations and resets, session expiry and revocation, per-account login limiting, CSRF/origin checks, single-use invitation/reset behavior under two concurrent attempts, and actor/target attribution for reset events. These tests use temporary SQLite databases and do not establish security under production load or multi-host operation.

Before integration, address and independently review at least:

- Persistent, shared rate limits for invitation/reset redemption and IP/global abuse, resource exhaustion and login-lockout recovery; current login verification holds a SQLite write transaction while hashing and can serialize requests.
- Audit completeness: failed login and rejected authorization events are not recorded as verified identities; invitation audit lacks the target account in the main event stream; retention, integrity and secure access are undefined. A single reviewed audit schema and migration are needed.
- An interactive bootstrap command; account reactivation, invitation reissue and administrator recovery; and protection against duplicate or lost administrative access.
- Session policy, rotation, secure reverse-proxy/HTTPS configuration, CSRF and origin behavior across the intended frontend deployment, token transport and application-wide no-store/log redaction.
- Complete route and object-level authorization, role and scope provisioning, engineering separation of duties, and safe handling of startup, read-side schema initialization and the ArcGIS background poller.
- A complete reviewed dependency lock and vulnerability review; migration, backup and restore rehearsals; independent security and end-to-end testing.

Existing operational app writes are not globally held, and the prototype does not authenticate or authorize its routes. Do not use the current prototype as production security.
