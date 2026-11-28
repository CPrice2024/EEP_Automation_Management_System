# Backend structure

`main.py` is the existing FastAPI application and registers the root-level
router modules for ArcGIS, assets, dispatch, reporting, reference data and
reconciliation. Their current paths and imports are retained for compatibility.

`local_auth` contains the isolated authentication, scoped access and sample
preview prototypes. `atlas_mvp_*`, `atlas_client.py`, `atlas_preview_http.py`
and `atlas_test_launcher.py` support a separate synthetic Atlas test preview.
The regular preview still uses disposable SQLite data; neither preview is a
production deployment.
`staging_security.py` and the staging hold provide the existing restrictions.

SQLite database files, reference data, configuration and backups are not
source modules and must not be moved as part of a code-only reorganization.
Any future router relocation needs import and startup tests for both the main
application and the isolated preview, plus preserved database path semantics.
