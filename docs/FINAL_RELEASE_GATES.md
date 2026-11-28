# EEP–SEMS: remaining gates to close the project

**State: Engineering MVP, NOT production-approved.** These are release acceptance criteria; no current evidence establishes they have passed.

## Gate 1 — Code ownership and route inventory
- Back up current SQLite and project sources with tested integrity checks.
- Inventory every active FastAPI route and identify any non-`/api` operations and WebSockets.
- Identify all client-supplied `reviewer`, `actor`, `owner`, and `approved_by` fields. Derive authenticated actor identifiers server-side.
- Remove demonstration write flags from production environment. Backups are not active vulnerabilities but should be outside runtime import paths.
- Create `.gitignore` and dependency manifests with reproducible versions and secure secret storage.

## Gate 2 — Organizational identity and authorization
- EEP approves an OIDC identity provider, token audience, issuer, JWKS URL, group/role mapping, and session policy.
- All write routes enforce backend RBAC and record-level rules; surveyors can view/update only assigned cases. Reviewer/approver cannot self-approve conflicting actions under segregation-of-duties policy.
- Audit includes verified authenticated subject, action, timestamp, immutable event identifier, source-revision identifier and reason.
- Verify unauthorized GET, POST, PATCH, DELETE, OAuth callbacks, background jobs, and WebSockets fail closed. JWT read-only mode does **not** authorize edits.

## Gate 3 — ArcGIS Enterprise integration
- EEP confirms authoritative feature services and layer owners. Prefer source GlobalID as reference key.
- EEP approves domains, equipment relationships, bay registers and QC rule catalogue.
- Run initial sync read-only; verify pages, pagination, token expiry, attachments, deletions and geometry/CRS.
- Design and test conflict detection with source `last_edited_date` before ever enabling write-back. Add least-privilege service account only after EEP approval.

## Gate 4 — Database, deployment and recovery
- Design PostgreSQL/PostGIS migration only if EEP workload requires it; test migration with sample and full copy, including rollback.
- HTTPS ingress, network segmentation, separate dev/test/prod environments and proper backup retention.
- Rehearse restore and measure actual recovery objectives. No production deployment on Vite dev server or Uvicorn `--reload`.
- Add CI build, frontend type-check, dependency scan, integration tests, access audit and operational logs without credentials.

## Gate 5 — User acceptance and formal handover
- Verify submission → QC → case → assignment → acknowledgment → correction → revalidation → engineering verification → acceptance register.
- Include duplicate identifiers, false matches, unverified reference records, expired tokens, malformed GPS, network loss and race/conflict testing.
- Complete EEP sign-off on security, engineering standards, data classification, surveyor policy, report outputs, SOP and training.
- Release status becomes `PRODUCTION_APPROVED` **only after** named authorized sign-off with documented evidence. This kit never emits that status automatically.
