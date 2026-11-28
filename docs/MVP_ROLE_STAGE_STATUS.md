# Remaining MVP work by role

This is a status of the current staging preview, not production sign-off. Both roles sign in. Administrators manage IT Support accounts and team/region scopes; IT Support can access only records in its granted scope. Engineering verification remains disabled pending EEP's designation of reviewers.

| Order | Work | Administrator | IT Support | Current state |
| --- | --- | --- | --- | --- |
| 1 | Persistent Atlas accounts and recovery | Create and manage accounts | Sign in and change password | Atlas account/session prototypes exist but are not connected; preview accounts are discarded on stop. |
| 2 | Team and region authorization | Create scopes and link accounts, cases and surveyors | Read only records covered by grants | Scoped SQLite staging prototype exists; needs Atlas integration and full operational endpoint coverage. |
| 3 | Surveyor and task operations | Monitor and manage authorized assignments | Work only within a shared case/surveyor scope | Registration and operational writes remain held; sample assignment and progress are disposable. |
| 4 | Asset, QC and remaining pages | Review authorized activity | Use authorized scoped views | Basic read-only assets, map and QC status exist. Reference, relationships, QC routing, reconciliation and reports need secure connections. |
| 5 | GIS and engineering review | Oversee approved processes | No automatic approval or source writes | ArcGIS remains authoritative; reviewers and write-back controls require separate designation and review. |
| 6 | Recovery, security and release | Review operational ownership and recovery | Participate in acceptance tests | Real backup/restore, independent review, full browser tests and approved rollout remain outstanding. |

The default legacy application is not fully authenticated. Do not treat a hidden sidebar item as authorization: each backend read and write must enforce the authenticated role and record scope. Existing data must not be migrated or deployed without a reviewed plan and the required approval.
