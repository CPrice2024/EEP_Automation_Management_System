# Local accounts: implementation proposal

Decision: use locally managed EEP-SEMS accounts. This is a proposal for approval, not an implemented security control or permission to migrate an existing database.

## First batch: isolated authentication foundation

1. Implement a separate authentication module with exactly two login roles, ADMIN and IT_SUPPORT, using a vetted password hashing library, cryptographically random session tokens stored only as hashes, and expiring, revocable sessions. Set HTTP-only, secure, same-site cookies for HTTPS and provide CSRF protection for cookie-authenticated writes. Define login throttling that works across application workers; fail closed if its backing store is unavailable.
2. Provide an interactive local bootstrap command, unavailable over HTTP, to create the first ADMIN without a default password. Refuse bootstrap when an administrator already exists. The password is entered by the operator without echo and never printed or stored in plaintext.
3. Allow ADMIN to create IT_SUPPORT accounts with a random, single-use, expiring password-setup invitation. Store only its digest. Deliver the invitation manually through an approved secure channel initially; do not send email automatically. Permit revocation and access deactivation. Reject replay and expired invitations atomically.
4. Define a verified principal and deny-by-default route dependencies. Derive new security audit actors from that principal. Keep all existing application writes held until each endpoint has explicit authorization, object-scope rules and tests. Do not change historic audit records.
5. Implement and test against temporary SQLite databases only. Do not attach these modules to the operational app or alter its database in this batch. Preserve the existing ArcGIS and engineering workflows.

## Acceptance tests for the first batch

- Bootstrap creates exactly one administrator; public registration is absent; password hashes and API responses never expose plaintext credentials.
- Correct login succeeds; wrong credentials, expired sessions, revoked sessions and repeated attempts are rejected according to policy; logout invalidates the session.
- Only ADMIN can create, disable or reset IT_SUPPORT access; IT_SUPPORT cannot change roles or create administrators.
- Invitations expire, cannot be reused and cannot activate a different account; concurrent consumption succeeds at most once.
- Cookie-authenticated writes reject missing or invalid CSRF protection; disabled accounts and sessions fail closed.
- Security events carry verified actor IDs and do not contain passwords, invitation tokens or session tokens.
- Existing tests and feature behavior remain unchanged; all tests run with isolated fixtures and no live ArcGIS access.

## Later approvals and decisions

An agreed engineering-review entitlement, team/region access scopes, audit retention policy and account recovery process are needed before enabling related operational actions. A versioned migration plan, verified backup and explicit migration approval are required before changing the operational database. Production deployment, credentials and ArcGIS changes remain separate approvals.
