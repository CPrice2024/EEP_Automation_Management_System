# EEP-SEMS Stage 10 navigation enhancement

Purpose: transform the Stage 10 single long screen into a multi-view dashboard without changing existing APIs or database records.

## Navigation
- Monitoring: Overview
- Asset data: Asset submissions, Geographic review, Test submission
- Quality & governance: Supervisor review, Engineering acceptance, Asset relationships
- Field operations: Surveyor dispatch
- Management: Reports & evidence

## Install
1. Stop Vite; leave FastAPI running.
2. Expand this ZIP into the project ROOT (`C:\Users\hp\Desktop\EEP-SEMS-Automation`).
3. In PowerShell at project root run `.
av_install\install_navigation.ps1`.
4. In another terminal run `cd frontend; npm run dev`.
5. Open `http://localhost:5173/#overview` or `#dispatch`.

The patch reads your *actual installed* App.tsx and checks for Stage 10 anchors. It creates a timestamped App backup before modifications; it will stop with an explanation instead of overwriting an unexpected version.

## IMPORTANT
- This is a navigation and UI improvement only, not new engineering rules or authenticated authorization.
- Route fragments such as `#acceptance-workspace`, `#dispatch-control` and `#mapping` remain supported, mapped to the new page names.
- Does not alter your backend or SQLite database.
- Keep `STAGE10_DEMO_WRITES` disabled when not demonstrating local write features.

## Rollback
1. Stop Vite.
2. In `frontend/src` restore the last `App_before_navigation_*.tsx.bak` to `App.tsx`.
3. Remove the import line `import './NavigationEnhancement.css'` if the restored file still includes it; alternatively delete `NavigationEnhancement.css`.
4. Restart Vite.
