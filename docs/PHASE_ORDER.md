# EEP-SEMS remaining production phases — ordered execution and acceptance gates

| Phase | Deliverable | Acceptance gate |
|---|---|---|
| P0 | Local backups, preflight and baseline API checks | Restorable SQLite backup, exact current code reviewed |
| P1 | EEP organizational OIDC login (ArcGIS Enterprise/IdP selected by EEP) | Signature, issuer, audience, expiry, subject, role claims verified; no anonymous API |
| P2 | Endpoint + record-level roles | Surveyor only sees assigned cases; engineer cannot self-approve; every mutation logs trusted server-side actor |
| P3 | ArcGIS authoritative asset integration | Real GlobalIDs and revision tracking; conflicts require review; workbook remains UNVERIFIED/READ_ONLY |
| P4 | PostgreSQL/PostGIS or enterprise DB, migration, backups | Test restore, schema versioning, encrypted backup, load and concurrency testing |
| P5 | HTTPS deployment, secret management, observability | TLS, no debug server, secrets rotated, alerting and retention policy |
| P6 | E2E operational UAT + engineering sign-off | Survey123 update → QC → case → assignment → correction → re-QC → independent approval, full audit |

**Current delivery**: backup + preflight tooling; fail-closed API lockdown middleware; OIDC authenticated READ-ONLY gate template; specifications/tests. No real EEP production sign-in or ArcGIS write-back has been performed.

Critical decisions required from EEP: identity provider, domain/hosting, organization ownership, asset authority by class, reviewers and escalation policy, security/data retention, database platform, test users, approved geometry/reference layers and edit permissions.
