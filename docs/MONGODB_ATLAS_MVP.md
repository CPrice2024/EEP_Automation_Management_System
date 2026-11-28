# MongoDB Atlas for the MVP

The regular launcher continues to use disposable SQLite. A separate experimental
Atlas launcher is available for synthetic test data only; it does not migrate or
change the existing SQLite or ArcGIS data and is not production-ready.

## First connection check

Use a separate Atlas test project or cluster with synthetic data only. Create a limited database user and configure the approved network access. The MongoDB driver is installed in the current backend virtual environment; the isolated development versions are recorded in `backend/requirements-atlas-test.txt`. This is not a production dependency lock.

From the project root:

```powershell
backend\.venv\Scripts\python.exe -B tools\check_atlas_connection.py
```

Enter the `mongodb+srv://` test connection string when prompted. Input is hidden; do not paste the connection string in chat or source files. The tool runs only a database ping and prints no driver exception or connection details. It does not connect the application, create users, or migrate data.

## Experimental Atlas test preview

This requires the dedicated `eep_sems_mvp_test` database, a built frontend,
the Atlas test dependencies, and OpenSSL. Use synthetic credentials only.
From the project root, choose a new namespace of lowercase letters, digits and
underscores and initialize it once:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start_atlas_test_mvp.ps1 -Namespace demo -Initialize
```

Create a temporary synthetic administrator password when prompted. Open
`https://127.0.0.1:8443`, accept the local self-signed certificate warning, and
sign in as `admin`. On later starts use the same namespace **without**
`-Initialize`; the test accounts and sample records persist. Initialization
refuses to overwrite an existing namespace. An interrupted initialization is
not automatically deleted or repaired.

If port 8443 is already in use, add `-Port 8444` and open
`https://127.0.0.1:8444` instead. The port and namespace should be the same
when returning to a running review; data persistence depends on the namespace.

The test service supports account invitations and activation, password reset,
deactivation, reinvitation, administrator recovery, scope management and audit,
and scoped reads of cases, case history, surveyors, assets and tasks. The local
Atlas launcher disables the per-account 15-minute login limit for sample
sign-in; a global short-window limit remains. The separate SQLite launcher is
unchanged. The Atlas launcher also enables synthetic surveyor registration, task
assignment and progress in the named test namespace. Those sample changes persist
across restarts; the SQLite sample launcher discards its changes when stopped.
Engineering verification, ArcGIS synchronization and real operational writes
remain disabled. Some old modules are not integrated into the signed-in preview.

Transmission-line, reference-QC and reconciliation pages read only synthetic
review records linked to an accessible case asset. Their candidates are not
computed from the Addis reference database and do not perform a merge or
engineering approval. Newly initialized sample namespaces include illustrative
records in a `reference_review` collection. Existing namespaces are not changed
or seeded automatically, so those pages can be empty. Do not reinitialize an
existing namespace; check Atlas collection limits before creating another sample
namespace. The legacy reference inventory and reconciliation engine still require
reviewed data mapping and scoped authorization before use with real records.

The tests use new prefixed synthetic collections and retain them in the dedicated
test database. Role isolation, account lifecycle, recovery and persistence have
automated tests; a complete browser review, concurrency/security review, backup
and restore, and the missing write workflows remain necessary. Fixed-window
throttling is not a complete distributed abuse defense. The current scoped read
queries also need scalability review.

See `docs/ATLAS_MIGRATION_REVIEW_PLAN.md` for the proposed mapping and review
gates. Do not transfer real data or deploy based on this test preview.
