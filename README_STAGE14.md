# EEP–SEMS Stage 14 — Geographic Field Operations Planning

## Scope
Adds a read-only geographic QC case worklist and SVG longitude/latitude point plot. Uses the existing Stage 10 dispatch cases joined to the existing source submissions through `submission_id`. No new asset registry, migration or external JavaScript dependency.

Only `FIELD_REVISIT` cases with plausible, finite, nonzero Ethiopia-screened coordinates appear in the point plot / GeoJSON. Missing or bad coordinates are retained in the worklist and counted as unmapped. `REFERENCE_REVIEW` and `DESK_REVIEW` cases are not portrayed as approved field visits. The approximate coordinate screen does not establish physical location at a substation.

**Limitations:** Not a road map or routing algorithm. No live GPS, automatic assignment, notifications, identity verification, source edits, ArcGIS writeback, official EEP approval or evidence certification. Current SQLite / local dispatch data are demonstration-only.

## Prerequisites
Stage 13 installed and running, including existing Stage 10 dispatch module. Backend venv at `backend\.venv\Scripts\python.exe`. Frontend source should have Stage 13 navigation markers.

## Install (PowerShell)
1. Stop Vite and FastAPI (`Ctrl+C`).
2. Copy ZIP to Downloads and extract into your project root:
```powershell
$root="$env:USERPROFILE\Desktop\EEP-SEMS-Automation"
Expand-Archive -LiteralPath "$env:USERPROFILE\Downloads\EEP_SEMS_Stage14_Field_Operations_Map.zip" -DestinationPath $root -Force
cd $root
.\stage14_install\install_stage14.ps1
```
The script checks Stage 13 anchors, makes timestamped `App.tsx`, navigation CSS and `main.py` backups, and adds the Stage 14 router once. It does not alter the SQLite database or existing APIs. If prerequisites are missing, it stops without adding the router.

3. Start backend in terminal 1 (read-only; *do not enable demo writes unless specifically testing Stage 10*):
```powershell
cd "$env:USERPROFILE\Desktop\EEP-SEMS-Automation"
& ".\backend\.venv\Scripts\python.exe" -m uvicorn main:app --app-dir backend --reload --reload-dir backend --host 127.0.0.1 --port 8000
```
4. Start frontend in terminal 2:
```powershell
cd "$env:USERPROFILE\Desktop\EEP-SEMS-Automation\frontend"
npm run dev
```
5. Visit `http://localhost:5173/#fieldops`.

## Endpoints
- `GET /api/field-operations/status` — mode and limitations
- `GET /api/field-operations/summary` — counts including unmapped cases
- `GET /api/field-operations/cases?category=FIELD_REVISIT` — worklist
- `GET /api/field-operations/geojson` — WGS84 Point features, FIELD_REVISIT only
- `GET /api/field-operations/export.csv` — worklist export, including desk review records

For GIS use, open the GeoJSON in QGIS or add a GeoJSON data source in your GIS environment. The GeoJSON uses `EPSG:4326` with geometry `coordinates: [longitude, latitude]`.

## Rollback
Stop servers; restore the timestamped `App_before_stage14_*.tsx.bak` and `NavigationEnhancement_before_stage14_*.css.bak` copies to `App.tsx` and `NavigationEnhancement.css`, and the `main.py.stage14_*.bak` copy to `main.py`. The additive Stage 14 files may remain unused. No data migration to reverse.

## Production prerequisites
Authenticated surveyor/supervisor accounts, approved assignment policies, verified facility boundaries, explicit ArcGIS Enterprise feature service integration, controlled service credentials, authoritative master asset references, and operational security validation.
