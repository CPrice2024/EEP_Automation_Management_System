
# EEP-SEMS Automation — Codex Project Instructions

## Project Purpose
Develop the Ethiopian Electric Power Substation
Engineering Management System (EEP-SEMS).

The platform integrates GIS asset registration,
Survey123/Field Maps, engineering quality control,
asset relationships, engineering acceptance,
surveyor dispatch, and field verification.

## Technology
- Backend: Python, FastAPI, Pydantic, SQLite
- Frontend: React, TypeScript, Vite
- GIS: ArcGIS Online / ArcGIS Enterprise
- Windows development environment
- Backend directory: backend/
- Frontend directory: frontend/

## Architecture
ArcGIS is authoritative for GIS source assets.
EEP-SEMS manages engineering QC, reconciliation,
review decisions, evidence and workflow history.

The Addis reference database is UNVERIFIED
read-only reference information.

## Existing Functionality
- Asset submissions and validation
- Survey123 / ArcGIS integration
- Substation, Bay and Equipment registry
- Engineering QC and reports
- Governance and evidence
- Acceptance screening
- Surveyor dispatch
- Routing and response monitoring
- Geographic field operations
- Addis Ababa asset registry
- Cross-dataset reconciliation

## Reference Inventory
31 substations
2,628 transmission towers
48 transmission-line references
77 review findings

Never assume reference records are verified assets.

## Critical Security Rules
1. Never trust client-supplied actor or reviewer identity.
2. Implement verified organizational authentication.
3. Enforce role and object-level authorization.
4. Keep operational write routes disabled until secured.
5. Preserve existing audit history.
6. Never automatically approve engineering records.
7. Never automatically dispatch unresolved QC findings.
8. Never overwrite ArcGIS source records without approval.

## Change Management
- Inspect existing code before editing.
- Create a backup before significant changes.
- Prefer small, reversible changes.
- Do not replace the whole application.
- Do not delete SQLite databases or backup files.
- Do not expose or print .env credentials.
- Do not upload project databases or private
  operational data to external services.
- Request approval before migrations, source
  edits, deployment, or destructive commands.
- Do not enable full-access permissions by default.

## Testing
Run the relevant Python tests after backend changes.
Run frontend build/type checks after frontend changes.
Document test results and unresolved failures.

## Development Workflow
For each task:
1. Inspect the existing implementation.
2. Explain the proposed changes.
3. Identify security and data risks.
4. Implement the approved changes.
5. Run relevant tests.
6. Report modified files and results.

## Immediate Development Priority
Complete:
1. Accurate API route inventory
2. Authentication and role authorization
3. Record-level surveyor permissions
4. Verified audit identities
5. ArcGIS Enterprise integration controls
6. Production database and deployment preparation
7. End-to-end testing and handover
