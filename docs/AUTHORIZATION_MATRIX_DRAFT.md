# Proposed authorization matrix

**For review only. None of these permissions is implemented.** Existing endpoints remain a localhost demonstration, with no application identity or registered global hold. Authorization defaults to deny until a control has been implemented and tested.

There are exactly two initial application roles: ADMIN and IT_SUPPORT. A separately approved engineering-review entitlement is an additional permission, not a third login role. Neither initial role by itself grants engineering verification, overrides QC, or authorizes ArcGIS source edits.

| Capability or existing route group | ADMIN | IT_SUPPORT | Conditions before enabling |
| --- | --- | --- | --- |
| Login, logout and account activation | Own account | Own account | Verified identity, protected session, expiration and rate limiting |
| Create, activate, deactivate and reset IT Support accounts | Yes | No | Controlled bootstrap, single-use invitation, verified audit; no public registration |
| Manage ADMIN accounts and role assignments | Yes, under approved policy | No | Prevent privilege escalation and loss of all administrators; audit every change |
| Security settings and system-wide audit | Yes | No | Server-side authorization and immutable or protected audit storage |
| Submission, dashboard, reference, reconciliation, reporting, field and response reads; associated exports | Yes | Within authorized scope | Read endpoints must be made genuinely read-only; apply object/region scope to lists, summaries and exports |
| Surveyor records and permitted dispatch case creation and assignment | Yes | Within authorized scope | Verified actor, scope checks, validation, auditable event, explicit action; no automatic dispatch |
| Routing preview and planning-case generation | Yes | Within authorized scope | Explicit action, no automatic assignment, duplicate protection and verified audit |
| Task status updates and evidence | Within approved workflow | Within approved workflow and scope | Enforce transition and actor rules; do not represent unverified surveyor actions as authenticated |
| Submission create/correct, registry links and evidence intake | Held | Held | Define data ownership, actor, object scope and review permissions before enabling |
| Submission approval, reopening or bulk QC revalidation | Held | Held | Separate approved engineering authority and policy; server-side QC and reason checks |
| Engineering verification and final acceptance | Only with independent approved entitlement | Only with independent approved entitlement | Independence, current source/QC checks and evidence; entitlement must not be self-granted |
| ArcGIS login, sync and any write-back | Held | Held | Separate integration authority, controlled background job and audit; no source write-back without separate approval |

Documentation endpoints and health checks need explicit exposure decisions. OAuth callbacks and current GET endpoints with database side effects need special treatment; a method-only write hold is insufficient. Access decisions must also cover background workers and direct service calls.

## Open decisions

1. EEP-approved organizational identity provider or locally managed application accounts, including account recovery and initial administrator provisioning.
2. Identity-to-role mapping, region/team scope and who approves scope changes.
3. Who receives and approves the independent engineering entitlement, and how conflicts of interest are enforced.
4. Whether account invitations are delivered by an approved external service or manually through a secure channel.
5. Backup, migration and rollback approval for account, authorization and audit schema.

Until these decisions and the security design are approved, keep operational writes disabled and do not apply schema changes. Tests must cover deny-by-default, wrong role, out-of-scope objects, privileged exports, forged identity, review separation, session expiry and audit attribution.
