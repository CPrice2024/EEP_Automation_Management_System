# Stage 10 — Surveyor Responsibility & Dispatch (localhost demo)

## Prerequisites
- Stage 6 `backend/relationship_registry.py` and Stage 9 `backend/stage9_acceptance.py` installed
- Existing `backend/main.py` and `frontend/src/App.tsx`
- FastAPI and Vite run in separate terminals

## Installation (non-destructive)
1. Stop both backend and frontend (`Ctrl+C`).
2. From `C:\Users\hp\Desktop\EEP-SEMS-Automation` back up the database using Python SQLite backup API and copy `backend/main.py`, `frontend/src/App.tsx`.
3. Extract this ZIP into the existing project root, adding these files only:
   - `backend/stage10_dispatch.py`
   - `frontend/src/DispatchControl.tsx`
   - `frontend/src/DispatchControl.css`
   - `install_stage10.ps1`
4. Run `.\install_stage10.ps1` in PowerShell. It creates backups and patches **only** import/router registration and frontend component placement. Script aborts if expected anchors are missing.
5. Keep ports bound to localhost. Enable demo writes only for local testing (no real employee records):
   `$env:STAGE10_DEMO_WRITES='1'`
6. Start backend from project root:
   `& '.\backend\.venv\Scripts\python.exe' -m uvicorn main:app --app-dir backend --reload --reload-dir backend --host 127.0.0.1`
7. Start frontend from `frontend`: `npm run dev`.
8. Confirm `http://127.0.0.1:8000/api/dispatch/status` says `writes_enabled: true` and browse `http://localhost:5173/#dispatch-control`.

## Test flow
- Add a **fictional/demo** surveyor.
- Open a case from a Stage 9 acceptance record. Choose `FIELD_REVISIT` only if the issue truly requires onsite work; otherwise choose `DESK_REVIEW`.
- Assign the case to the surveyor with a future deadline.
- In case management: `ACKNOWLEDGE` → `START` → `SUBMIT` (requires source/evidence reference) → `DEMO_VERIFY_CLOSE` or `RETURN_FOR_REWORK` (requires a reason).
- Export `GET /api/dispatch/export.csv`.

## Boundaries
- **No authentication/RBAC**: demo actor names are free text; cannot prove who acknowledged or verified. Don't expose on public networks or use for real staff assignment or formal EEP approval.
- No automatic notifications, no actual field routes, no ArcGIS write-back, no attachment upload, no SLA escalation scheduler.
- Existing Stage 5 review statuses, Stage 6 reference tables, Stage 8 evidence and Stage 9 acceptance results remain unchanged.
- Stage 10 uses `sems_dispatch_*` tables in the *same* SQLite file via `relationship_registry.conn`.
- Task statuses represent demonstration workflow records only, not verified human performance.

## Rollback
1. Stop both servers.
2. Copy the `*_before_stage10_*` backup files listed by installer back to `backend/main.py` and `frontend/src/App.tsx`.
3. To discard demo dispatch data entirely, restore the database backup from **before** installation; warning: this would also discard any later edits to other tables. Prefer leaving additive tables in place.
4. Restart the earlier stage.

## Future production gates
Organization SSO/OIDC, RBAC, trusted actor identities, supervisor authorization, task ownership checks, immutable audit policy, ArcGIS GlobalID joins, original/changed feature revision comparison, notifications, offline sync, verified engineering decision, and deployment behind HTTPS.
