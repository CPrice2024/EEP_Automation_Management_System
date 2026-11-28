# EEP-SEMS Production Completion Kit (non-destructive)

This package DOES NOT complete a real production launch. It provides working preflight, consistent backup, fail-closed middleware, and ordered deployment/acceptance plans.

## Installation
1. Stop FastAPI. Keep project restricted to localhost, disable `STAGE10_DEMO_WRITES`.
2. Download/unzip this package into `C:\Users\hp\Desktop\EEP-SEMS-Automation`.
3. From project root run `.\backup_project.ps1` and check success.
4. From project root run `.\run_production_preflight.ps1`.
5. Read `security_audit_output/production_preflight.json` and `docs/PHASE_ORDER.md`.
6. Run local tests: `& '.\backend\.venv\Scripts\python.exe' -m unittest discover -s tests -p test_gate.py -v` (ensure tests from ZIP extracted).

## Optional LOCKDOWN gate — use only after backing up and reviewing route coverage
In `backend/main.py`, after the FastAPI `app` exists:
```
from production_ready.gate import EEPProductionGate
app.add_middleware(EEPProductionGate)
```
Then set `$env:EEP_SECURITY_MODE='lockdown'` BEFORE starting uvicorn. All `/api/*` reads return 503 and all writes return 403. This is a safe HOLD, not normal app operation. Other routes (including auth login and Swagger) are NOT covered: audit all routes and disable/secure non-API mutation endpoints before exposure.

## Future authenticated READ-ONLY gate (requires EEP identity provider)
Install dependency `PyJWT[crypto]>=2.10,<3` in verified Python virtualenv. Configure environment:
- EEP_SECURITY_MODE=oidc_readonly
- EEP_OIDC_ISSUER=https://YOUR_EEP_ISSUER
- EEP_OIDC_JWKS_URL=https://YOUR_EEP_JWKS
- EEP_OIDC_AUDIENCE=YOUR_REGISTERED_API_AUDIENCE
- EEP_OIDC_ROLE_CLAIM=roles
- EEP_ALLOWED_READ_ROLES=eep_viewer,eep_engineer

JWTs are verified with RS256, signature, issuer, audience, expiry, time and role list. **Do not invent real provider values**. API writes remain blocked. Review ALL OTHER paths and any direct FastAPI routes that don't start with `/api/` before using this gate. Claims-to-role mapping must be signed-off by EEP.

## Important limitations
- The gate does not implement login UI, token fetching, refresh, fine-grained record permissions, CSRF policies for cookie auth, secure ArcGIS writeback or deployment.
- `/api/*` protection cannot protect other write endpoints: enumerate all routes before production. In particular `/auth/arcgis/...` and any routes outside `/api/` must be separately reviewed.
- Treat as **development hardening kit only**. Never expose your current MVP to internet or untrusted LAN.
