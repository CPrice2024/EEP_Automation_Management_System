# Isolated backend test baseline

The Stage 9, 10, 12 and 14 smoke tests passed against temporary SQLite fixtures on Windows. Stage 14's fixture was updated to close its temporary connections on context exit. The original fixture is backed up under `backups/codex_tests_20261126`.

The missing HTTP test-client dependency was installed under `test_deps`, separate from the application virtual environment. Its resolved versions are listed in `backend/requirements-test.txt`. The test dependency list is not a complete backend or production lockfile. In this environment, these installed files required the same elevated sandbox access as the installation to run the tests.

From the project root, after installing dependencies into the isolated target, run each stage test in a separate process with `PYTHONPATH` including `test_deps` and `backend` and `PYTHONDONTWRITEBYTECODE=1`. Tests use temporary databases; do not import the full application against operational data because application import and startup can initialize tables.

The frontend build and type check passed in the preceding batch, and lint passed with warnings. Browser interaction and responsive rendering have not been verified: no browser automation tool was available in this session.
