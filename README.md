# EEP-SEMS project guide

This repository contains the existing EEP-SEMS application and its local MVP preview. The preview uses temporary sample data; it is not a production deployment.

## Where to find things

| Location | Purpose |
| --- | --- |
| `backend/` | FastAPI application, API modules, local authentication prototype, and local databases. Read `backend/AGENTS.md` before changing this area. |
| `frontend/` | React and TypeScript application. Source is in `frontend/src/`; staging-specific components are in `frontend/src/staging/`. |
| `tests/` | Python security, staging, and preview tests. |
| `docs/` | Stage review packets and implementation notes. |
| `backups/` | Existing project backups and snapshots. Preserve these. |
| `sample_data/` | Sample data for development and review. |
| `start_local_mvp.ps1` | Starts the local, temporary MVP preview from the project root. |
| `*_install/`, `production_ready/`, `security_ready/` | Earlier stage packages and supporting material. Their scripts can rely on their existing paths. |
| `auth_test_deps/`, `test_deps/` | Existing local test dependencies. |

Keep existing databases, backup files, installer packages, and historical source snapshots in place until their owners and dependencies have been verified. ArcGIS is authoritative for GIS source assets; the Addis reference database is unverified reference data.

## Local preview

From the project root in PowerShell:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start_local_mvp.ps1
```

Follow the prompts to create a temporary administrator password, then use the local address printed by the script. Preview accounts and changes are discarded when the preview stops. Use sample credentials only.

For frontend checks, from the `frontend` directory run `npm.cmd run lint` and `npm.cmd run build`. A normal build replaces `frontend/dist`, so avoid it while someone is using the preview; use a separate Vite output directory for checks instead.

Operational writes, engineering verification, and ArcGIS synchronization require their existing security and approval controls; the preview is not evidence of production readiness.

## Preparing a GitHub repository

The `.gitignore` excludes local environment files, databases, certificates, dependencies, builds, backups, and historical source snapshots. Keep the Atlas connection string and other credentials in a local environment file or a deployment secret store; do not commit them. Atlas data and the local reference databases are not included in a Git checkout.

Review the files and staged changes before publishing. Connect your own GitHub repository after choosing its visibility:

```powershell
git status
git diff --cached --stat
git remote add origin <your-github-repository-url>
git push -u origin main
```

The GitHub Actions workflow runs isolated Atlas prototype tests and builds the authenticated frontend; it does not verify a live Atlas or ArcGIS connection or establish production readiness.
