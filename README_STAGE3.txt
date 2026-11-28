EEP-SEMS STAGE 3: PRIVATE ARCGIS AUTHENTICATION (LOCAL MVP)

1) Keep your EEP-SEMS backup. Stop FastAPI while editing.
2) Extract ZIP into C:\Users\hp\Desktop\EEP-SEMS-Automation (creates backend/arcgis_oauth.py and backend/.env.example).
3) Copy backend/.env.example to backend/.env. Insert Client ID. Client Secret can remain empty when using PKCE; if using it, it stays server-side in .env.
4) Add the following 2 lines to the VERY END of backend/main.py (once only):
    from arcgis_oauth import router as arcgis_router
    app.include_router(arcgis_router)
5) In a terminal at project root run:
    & ".\backend\.venv\Scripts\python.exe" -m pip install requests python-dotenv
6) Restart API:
    & ".\backend\.venv\Scripts\python.exe" -m uvicorn main:app --app-dir backend --reload --reload-dir backend
7) Open http://127.0.0.1:8000/auth/arcgis/login in your browser, sign in and consent.
8) Open http://127.0.0.1:8000/api/arcgis/metadata (expect fields). If 403: check privileges.
9) In Swagger http://127.0.0.1:8000/docs POST /api/arcgis/sync -> Try it out -> Execute.
10) Existing EEP-SEMS React dashboard should show S123-CB-001. Click Refresh.

IMPORTANT:
- This demo stores the user's token in server memory, so ONLY run on localhost and do not share the service with other users. For production use encrypted per-user sessions and token refresh.
- This connector is read-only toward ArcGIS. It imports up to the first 200 records once using ObjectID-based idempotency; edits aren't synchronized yet.
- Restrict ArcGIS feature-layer access. Do not share tokens, passwords or secrets, do not expose .env.
- Protect the local repo: add backend/.env and *.db to .gitignore.
- Restart clears in-memory login; reauthenticate when needed.
