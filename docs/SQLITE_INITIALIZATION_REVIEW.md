# SQLite initialization review — 26 November 2026

This is a static review. No migration or application startup was performed.

`main.py` initializes the relationship registry at import, and its lifespan creates submission and audit tables and may add submission columns. ArcGIS synchronization and the ArcGIS conflicts GET call `ensure_tables`, which can create tables and add columns. Relationship and engineering-report GETs initialize registry tables. Governance GETs initialize registry and evidence tables. Acceptance GETs call `_prepare`, which initializes registry and governance tables. Dispatch and response GETs and field-operations GETs call dispatch table initialization. Routing preview initializes acceptance and dispatch tables. OAuth callback can start a background synchronization that writes local data.

Consequently, merely blocking non-GET HTTP methods does not guarantee read-only behavior. The ArcGIS poller and import-time/lifespan database work also sit outside an HTTP-method gate.

Before changing initialization behavior, establish an approved, versioned schema process and isolated test database. Decide how an uninitialized database fails, how existing installations are assessed and backed up, and how the ArcGIS poller is disabled by default. Test startup, read requests and background jobs independently. Existing data and audit history must be preserved. This design must not be applied to the operational database without approval.

## Connection lifetime repair

The relationship registry's SQLite connection context now closes the connection after the existing commit or rollback. The Stage 9 fixture and dedicated commit/rollback tests pass on Windows. This does not alter schema or authorization. Other connection factories should be reviewed individually, including their use outside a context manager, before applying a similar change.

## Test dependencies

The current backend virtual environment contains FastAPI 0.165.0, Starlette 1.10.0, Pydantic 2.14.4, python-dotenv 1.2.4, requests 2.34.2 and uvicorn 0.54.0. Its Starlette test client requires an HTTP client package; neither httpx2 nor httpx is installed. An attempt to install httpx2 into a separate project-local test directory failed because network access was blocked. These observations are not a validated or complete dependency lock; resolve and test a lockfile in an environment with approved package access.
