# Stage 13 — Response, Evidence & Deadline Monitoring

## Purpose
A read-only operations register built on existing Stage 10 cases, tasks and events. It **does not** authenticate actors, notify people, change cases, review evidence against ArcGIS, or perform official EEP approvals.

## Install
1. Ensure Stage 12 installed and working. Stop backend and Vite.
2. Back up your entire project. The installer will create backups for files it changes.
3. Extract ZIP into `C:\Users\hp\Desktop\EEP-SEMS-Automation`.
4. From PowerShell at project root: `.\stage13_install\install_stage13.ps1`.
5. Restart backend: `& '.\backend\.venv\Scripts\python.exe' -m uvicorn main:app --app-dir backend --reload --reload-dir backend --host 127.0.0.1`.
6. Start frontend from frontend folder: `npm run dev`.
7. Open `http://localhost:5173/#response`.

## Endpoints
- `GET /api/response/status` — design limitations
- `GET /api/response/summary` — case overview
- `GET /api/response/cases` — individual case response detail
- `GET /api/response/export.csv` — Excel-compatible register

## How it works
Reads existing Stage 10 cases, assignees, deadlines and immutable event records. The first acknowledgement and first submission timestamps are derived from events. Time differences are measured in elapsed hours. An open case is overdue when its due timestamp is past. An unassigned case has no SLA yet. A demo-closed case is not treated as overdue, even if closure happened late; no historical SLA adjudication is claimed.

## Safety and operating boundaries
- Dashboard values are derived from unverified **demo actor name strings**; no employee performance conclusions.
- Evidence references are strings only, not proof that ArcGIS source revisions were corrected.
- The module is read-only; never grants approvals or dispatches surveyors.
- No email/SMS/Telegram alerts are sent.
- Requires authenticated identities, EEP-approved SLA policy and a source-revision verifier before production use.

## Rollback
Stop servers. Restore `App_before_stage13_*.tsx.bak` to `frontend/src/App.tsx`, and `NavigationEnhancement_before_stage13_*.css.bak` to `frontend/src/NavigationEnhancement.css`. Restore matching `backend/main.py.stage13_*.bak` to `backend/main.py`. The added standalone files can remain unused.
