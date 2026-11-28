# Simple local MVP preview

This is a local review version with synthetic data. It supports administrator and IT Support sign-in, account recovery, explicit region/team assignments, and read-only cases, surveyors, tasks and case history. It does not enable operational writes, ArcGIS synchronization, or engineering approval. It is not the operational application and is not approved for real records or deployment.

## Start the preview

The local virtual environment must include the existing backend dependencies and `argon2-cffi`. Use PowerShell from the project root. Choose two new file names for the synthetic databases; the setup refuses to overwrite existing files. You also need an HTTPS certificate and private key in PEM format for `127.0.0.1`. Use a certificate trusted by your browser and keep its private key private. Do not use an operational database or a production private key.

```powershell
$env:PYTHONPATH = 'backend;auth_test_deps'
backend/.venv/Scripts/python.exe -m local_auth.bootstrap_cli --database mvp_auth_sample.db --username admin
backend/.venv/Scripts/python.exe -m local_auth.mvp_sample --database mvp_data_sample.db
```

The first command asks for the initial password without displaying it. For the frontend, build the staging version:

```powershell
Push-Location frontend
$env:VITE_EEP_STAGE2 = '1'
npm.cmd run build
Remove-Item Env:VITE_EEP_STAGE2
Pop-Location
```

Start the local server, replacing the certificate paths with your own local test certificate and key:

```powershell
backend/.venv/Scripts/python.exe -m local_auth.mvp_preview --auth-db mvp_auth_sample.db --data-db mvp_data_sample.db --frontend frontend/dist --cert path/to/local-cert.pem --key path/to/local-key.pem
```

Open `https://127.0.0.1:8443` and sign in as `admin`. The sample case, surveyor, task and event appear for the administrator. To try IT Support access, create an account and a region or team in Administration; explicitly assign that user, case and surveyor to the same scope. Copy the sample IDs from the lists. The task appears to IT Support only when both its case and surveyor share an assigned scope.

Stop the server with Ctrl+C. To restore the regular frontend build, run `npm.cmd run build` in `frontend` with `VITE_EEP_STAGE2` unset.

## Before real use

EEP must verify user and record assignments, designate any engineering reviewers, and review security, backups and operational workflows. The existing default app is still unauthenticated. Operational writes remain disabled in this preview; using real data, applying migrations or deploying requires the previously requested separate approval and review.
