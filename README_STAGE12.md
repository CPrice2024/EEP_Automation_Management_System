# EEP–SEMS Stage 12 — QC Case Routing (local demonstration)

## Scope

This stage reads Stage 9 acceptance findings and creates **unassigned Stage 10 planning cases** on explicit request only. It offers suggested responsibility **teams**, not named surveyor assignments. It does **not** edit Survey123, ArcGIS, QC results, submission approvals, or source reference data. It does **not** automatically monitor changes, assign staff, send alerts, or close cases.

## Requirements

- Stage 9 `backend/stage9_acceptance.py` and API already installed.
- Stage 10 `backend/stage10_dispatch.py` installed and functioning.
- Stage 11 frontend navigation installed (includes `AssetIntelligence.tsx`).
- Existing backend virtualenv with FastAPI and Pydantic.
- Keep all services limited to localhost. Stage 10 demo writes are not authenticated.

## Install

1. Stop the backend and Vite terminals (Ctrl+C). Ensure Stage 11 works before patching.
2. Download the ZIP to `%USERPROFILE%\Downloads`.
3. In PowerShell from any folder:

```powershell
$root = "$env:USERPROFILE\Desktop\EEP-SEMS-Automation"
Expand-Archive -LiteralPath "$env:USERPROFILE\Downloads\EEP_SEMS_Stage12_QC_Routing.zip" -DestinationPath $root -Force
cd $root
.\stage12_install\install_stage12.ps1
```

The installer validates prior stages and backs up `backend/main.py`, `frontend/src/App.tsx` and `NavigationEnhancement.css`. It adds `app.include_router(stage12_router)` once and a `#routing` page. It does not overwrite your SQLite database or `.env`.

4. Backend (terminal A):

```powershell
cd "$env:USERPROFILE\Desktop\EEP-SEMS-Automation"
# Omit this line if you want PREVIEW ONLY.
$env:STAGE10_DEMO_WRITES = "1"
& ".\backend\.venv\Scripts\python.exe" -m uvicorn main:app --app-dir backend --reload --reload-dir backend --host 127.0.0.1 --port 8000
```

5. Frontend (terminal B):

```powershell
cd "$env:USERPROFILE\Desktop\EEP-SEMS-Automation\frontend"
npm run dev
```

6. Check:

- http://127.0.0.1:8000/api/routing/status
- http://127.0.0.1:8000/api/routing/preview
- http://127.0.0.1:8000/docs
- http://localhost:5173/#routing

## Workflow

- Preview shows acceptance-derived candidates with suggested action and team.
- Reference gaps are `REFERENCE_REVIEW` (desk); they do NOT trigger site visits.
- Only failures classified as physical GPS problems suggest `FIELD_REVISIT`, and supervisor must still confirm.
- Click **Generate unassigned cases** to create planning cases with audit events in existing Stage 10 tables. Existing `(submission_id, rule_code)` pairs are skipped, never overwritten.
- Open Stage 10 Dispatch and assign a real registered surveyor only after human triage.
- `POST /api/routing/generate` defaults to `dry_run=true`; send `{"dry_run":false,"include_reference_gaps":true}` only when you intend to create demonstration cases.

## Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/routing/status` | Safety and mode information |
| GET | `/api/routing/preview?include_reference_gaps=true` | Read-only QC case suggestions |
| POST | `/api/routing/generate` | Dry run or gated unassigned case creation |
| GET | `/api/routing/export.csv` | Download suggested routing register |

## Cautions / known limitations

- No ArcGIS notification or source edit occurs.
- Stage 12 uses heuristic issue categories derived from Stage 9, not an EEP-approved engineering ruleset.
- Stage 10 uniqueness is `(submission_id,rule_code)`, so a resolved and reopened problem needs a future issue-occurrence/version model; it is **not** automatically generated as a new case here.
- Case creation is manual, not a background/scheduled worker. `STAGE10_DEMO_WRITES=1` enables unauthenticated demo mutation; do not use it on a shared/production server.
- Do not interpret an `EXISTING` or `PASSED` label as formal EEP engineering approval.
- The packages were tested against locally reconstructed prior-stage module structures, not your current Windows filesystem. Backups and checks are intentionally conservative.

## Recovery

If navigation breaks, stop Vite, restore the most recent `frontend/src/App_before_stage12_*.tsx.bak` to `frontend/src/App.tsx` and similarly restore the `NavigationEnhancement_before_stage12_*.css.bak` file. Restore the latest `backend/main.py.stage12_*.bak` if the router causes backend startup trouble. The additional `stage12_routing.py` file is inert when not registered. Data remains in the Stage 10 case tables only if you explicitly generated cases; restoring source files does **not** delete those records.
