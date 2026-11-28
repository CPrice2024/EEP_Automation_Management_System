# Security and data design for review

This is a proposed design, not an implemented control or approval to migrate. Keep the existing operational application isolated and its demo writes disabled. Its current routes are not protected by the standalone hold.

## Initial containment

- Put the complete application behind a fail-closed boundary that defaults to denying access, including non-API routes and exports. Stop background synchronization and all database initialization until explicitly configured. A method-only HTTP gate is insufficient because some GETs and startup code change SQLite.
- Validate the boundary using an isolated app and temporary database before it is connected to existing data. Document the operational startup and recovery procedure.

## Identity and permissions

- Use an EEP-approved identity provider if available. If local accounts are selected, use a vetted password-hashing and session implementation, never plaintext passwords, and require HTTPS. Choose and lock dependencies after supply-chain review.
- Bootstrap the first ADMIN through a documented local administrative command with explicit operator action, no default credentials and an audit event. Do not expose public registration.
- ADMIN can provision and disable IT_SUPPORT accounts and manage approved settings. IT_SUPPORT can perform only explicitly allowed surveyor and task operations. Both are application login roles; authorization remains server-side and defaults to deny.
- An invitation is random, single-use, time-limited and stored only as a digest. Deliver it through an approved secure channel; consume it atomically and do not return passwords. Define revocation, account recovery, rate limiting and session expiry. Log successful and failed authentication without secrets.
- Neither role alone grants engineering verification or authority to bypass QC. Design and obtain EEP approval for an independent engineering-review entitlement and separation-of-duties policy before enabling verification. Do not infer reviewer authority from a client field.
- Authorize each endpoint, record, export and background action. Derive human and service actors from verified credentials. Preserve existing demo audit values as historical unverified assertions; never relabel them as authenticated.

## Data and workflow

- Inventory and preserve existing submission, registry, dispatch, assignment, evidence and audit IDs. Build a field-by-field mapping from existing Stage 10 case/task states to the proposed workflow, including unsupported or ambiguous transitions. Do not duplicate cases, silently promote states or fabricate an assignment history.
- Design new user, invitation and audit structures and any surveyor/task extensions as versioned migrations with constraints, tested on copies. Record backup integrity and restoration evidence first; define rollback and treatment of irreversible transformations. Do not apply to operational SQLite without explicit approval.
- Addis reference records remain read-only and UNVERIFIED. Reconciliation suggestions are advisory. ArcGIS remains authoritative; writes back to the source remain disabled pending a separately approved contract.

## Evidence before enabling access

Test anonymous and invalid credentials, expiry, invitation replay, brute-force limits, role escalation, cross-user record access, task transitions, independent engineering decisions, audit attribution, protected exports, startup and poller containment, and recovery from backup. Demonstrate current workflow compatibility on isolated fixtures. Obtain EEP review of the provider, permissions and engineering entitlement before implementation or enabling operational access.
