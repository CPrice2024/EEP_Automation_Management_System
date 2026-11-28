EEP-SEMS MVP — STAGE 2 (Correction, Review, Audit)

This update replaces ONLY backend/main.py and the frontend UI files.
It does NOT contain a database and must NOT overwrite backend/eep_sems.db.

Before installation:
1. Keep the verified Desktop/EEP-SEMS-MVP-Backup.zip from your previous step.
2. Stop the FastAPI server (Ctrl+C in its terminal).
3. Stop the Vite server (Ctrl+C in its terminal).

Installation (PowerShell; use ONE LINE at a time):
$root = "$env:USERPROFILE\Desktop\EEP-SEMS-Automation"
Expand-Archive -LiteralPath "$env:USERPROFILE\Downloads\EEP_SEMS_Stage2_Review_Approval.zip" -DestinationPath $root -Force

Start backend in its own terminal:
cd "$env:USERPROFILE\Desktop\EEP-SEMS-Automation"
& ".\backend\.venv\Scripts\python.exe" -m uvicorn main:app --app-dir backend --reload --reload-dir backend

Start frontend in a SECOND terminal:
cd "$env:USERPROFILE\Desktop\EEP-SEMS-Automation\frontend"
npm run dev

Open the local URL Vite prints (e.g. http://localhost:5173 or 5174).

TEST:
1. Under Latest submissions, click Review for the earlier EEP-CB-001 record.
2. Choose Correct fields (or the table's Correct button).
3. Change bay_code to BAY-02 and voltage to 132. Click Save & rerun QC.
4. Verify QC status becomes PASSED and issues become empty.
5. Enter a demo supervisor label and click Approve passed QC.
6. Verify the audit trail includes CORRECTED_AND_RECHECKED and APPROVED.
7. View approved records: http://127.0.0.1:8000/api/approved-assets.

Endpoints added:
PUT  /api/submissions/{id}          Update and rerun QC
POST /api/submissions/{id}/review   Approve or reject
GET  /api/submissions/{id}/history  Audit events
GET  /api/approved-assets           Approved demo register

Existing endpoint compatibility:
GET /api/submissions, POST /api/submissions, GET /api/dashboard/summary
are retained. On startup the app adds review_status and updated_at columns
and an audit_events table to the EXISTING SQLite database.

LIMITS:
No authentication or role-based protection. Reviewer name is a demo label.
Approved assets remain in local SQLite, NOT ArcGIS Enterprise.
No validated bay GlobalID, relationship-class enforcement, or Esri write-back.
Do not expose this prototype to a public network or use it for production EEP assets.

If your ZIP filename has a suffix, use the actual filename reported by:
Get-ChildItem "$env:USERPROFILE\Downloads" -Filter "EEP_SEMS_Stage2*zip"
