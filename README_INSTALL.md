# EEP–SEMS Final Hardening & Handover Kit

This is an **additive, non-destructive** security/test package. It does **not** finish a secure EEP deployment, and it does not edit the main application automatically.

## 1. Installation
Download the ZIP and run in **PowerShell**, with FastAPI stopped:

```powershell
$root = "$env:USERPROFILE\Desktop\EEP-SEMS-Automation"
Expand-Archive "$env:USERPROFILE\Downloads\EEP_SEMS_Final_Hardening_Kit.zip" -DestinationPath $root -Force
cd $root
```

Run existing tested backup command before adding middleware:

```powershell
.\backup_project.ps1
```

## 2. Route inventory and local tests

```powershell
& '.\backend\.venv\Scripts\python.exe' .\route_inventory.py
& '.\backend\.venv\Scripts\python.exe' -m unittest discover -s tests -p test_global_hold.py -v
```

Open `security_audit_output\route_inventory.csv`, and inspect **every** row, especially POST/PUT/PATCH/DELETE routes and `/auth/arcgis` routes. Static parsing cannot certify authorization; include any dynamically registered routes in manual review.

## 3. Optional global lockdown mode (NOT automatically installed)

Add the following once to `backend/main.py` **after FastAPI app initialization**, with backups and an explicit maintenance window:

```python
from security_final.hold import EEPGlobalSecurityHold
app.add_middleware(EEPGlobalSecurityHold)
```

Start a *local-only* instance:

```powershell
Remove-Item Env:\STAGE10_DEMO_WRITES -ErrorAction SilentlyContinue
$env:EEP_FINAL_SECURITY_MODE = 'lockdown'
& '.\backend\.venv\Scripts\python.exe' -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Expected: GET **all** routes, including `/docs`, return HTTP **503**; POST/PATCH/DELETE all return **403**. This mode intentionally makes the app inaccessible for normal use. To restore locally, stop Uvicorn, remove the `app.add_middleware` lines, and restart.

## 4. OIDC read-only (future EEP configuration)

Once EEP supplies **verified** OIDC issuer/JWKS/audience and approved roles, install `PyJWT[crypto]` and set `EEP_FINAL_SECURITY_MODE=oidc_readonly`, `EEP_OIDC_ISSUER`, `EEP_OIDC_AUDIENCE`, `EEP_OIDC_JWKS_URL`, `EEP_ALLOWED_READ_ROLES`, `EEP_OIDC_ROLE_CLAIM`. The mode verifies JWT signatures and roles; **all writes stay blocked**. It does not provide login/token issuance, cookies, role-based writes, or ArcGIS edit permissions. Browser UI needs an approved token-acquisition flow first. Claims and permissions must be approved by EEP.

## 5. Final project sign-off
Read `docs\FINAL_RELEASE_GATES.md`. No automatic `PRODUCTION_APPROVED` claim is made. Provide the route inventory, audit findings, logs, test results, and signed acceptance criteria to EEP security and engineering owners.
