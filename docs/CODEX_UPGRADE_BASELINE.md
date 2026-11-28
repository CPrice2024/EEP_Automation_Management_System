# Upgrade baseline — 26 November 2026

This is an initial static assessment and test baseline, not a release certification.
There is no root AGENTS.md; backend/AGENTS.md contains project instructions.
The workspace was not a Git repository when inspected.

- ArcGIS owns authoritative GIS source records. Addis reference data is read-only and unverified.
- Existing surveyors, assignments and activity use the Stage 10 dispatch tables. Preserve their IDs and history when designing expanded workflows.
- Application users and client-supplied audit identities are not authenticated. The standalone security holds are not registered on the application. Some GET requests initialize SQLite tables; OAuth callback can trigger sync.
- The root route-inventory utility was corrected to use the repository root, include registered router prefixes, and print results without overwriting audit files. Its static output excludes FastAPI documentation routes and requires manual review for side effects.
- Backup of the original utility: backups/codex_phase1_20261126/route_inventory.py; SHA-256 verified at creation.

## Baseline checks

- Security-hold unit tests: 14 passed; these do not establish protection of the running app.
- Stage 9 assertions passed, but the process failed when Windows could not remove its open temporary SQLite database.
- Stage 10 and 12 tests could not start: the installed Starlette test client requires missing httpx2. Stage 14 outcome was not confirmed.
- Frontend TypeScript and production build passed. Lint passed with 15 warnings, including React effect and hook-dependency warnings.
- No application runtime, migrations, ArcGIS connection, or production data writes were performed. Build artifacts were generated locally.

## Planned sequence

1. Repair isolated test setup and dependency reproducibility; inspect the GET side effects and startup schema initialization.
2. Design the fail-closed application boundary and account/role model for approval before security-sensitive implementation.
3. Consolidate the navigation and build accessible reusable UI while preserving existing pages and URLs.
4. Implement approved identity, backend authorization, audit attribution and secure account provisioning.
5. Extend surveyor and task workflows over existing dispatch records only after an approved schema and migration plan.
6. Integrate asset, QC, reference and reconciliation views without changing source ownership or approval rules.
7. Test existing and new workflows, restore, security, performance and deployment readiness in isolated environments.

Do not run migrations, enable unrestricted writes, change production credentials, or write to external systems without approval. Back up before changing existing files.
