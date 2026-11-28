# EEP–SEMS Stage 11 — Asset Intelligence & Action Queue

This is a **frontend-only, read-only** enhancement for the Stage 10 navigation layout (`EEP_NAV_V1`). It does not change FastAPI, SQLite, ArcGIS, source data, or approval outcomes.

## Installation
1. Stop Vite (`Ctrl+C`). Keep a copy of your project.
2. Extract this archive into `C:\Users\hp\Desktop\EEP-SEMS-Automation`.
3. From project root run ` .\stage11_install\install_stage11.ps1 `.
4. In `frontend`, run `npm run dev`; navigate to `http://localhost:5173/#intelligence`.

The installer validates required navigation anchors before making any changes and backs up App.tsx and NavigationEnhancement.css. It is safe to rerun; already-patched installations are skipped.

## API reads
- `GET /api/submissions`: required.
- `GET /api/acceptance/records`: optional. A warning is shown if unavailable.
- `GET /api/dispatch/cases`: optional. A warning is shown if unavailable.

Data is matched by submission ID. There is no new backend endpoint and no write operation.

## Rollback
Stop Vite and restore `frontend/src/App.tsx` from the newly created `App_before_stage11_*.tsx.bak` and `frontend/src/NavigationEnhancement.css` from `NavigationEnhancement_before_stage11_*.css.bak`. The added AssetIntelligence files may safely remain unused.

## Limitations
- Existing Stage 9 references are drafts until independently verified.
- Neither PASS nor APPROVED is formal EEP engineering acceptance.
- Dispatch statuses are local demonstrations, not authenticated assignments.
- This page does not create cases or change ArcGIS assets.
