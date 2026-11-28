# Try sample task assignment

This feature is a local MVP demonstration. The preview creates a new temporary synthetic dataset at startup and discards it when stopped. It does not use an existing operations database. The feature is not mounted in the normal backend or the default read-only preview and must not be used for real assignments.

Follow the account and HTTPS certificate setup in `MVP_LOCAL_PREVIEW.md`, and build the staging frontend with `VITE_EEP_STAGE2=1`. Then start the preview from the project root, using your own local test certificate paths:

```powershell
$env:PYTHONPATH = 'backend;auth_test_deps'
backend/.venv/Scripts/python.exe -m local_auth.mvp_preview --auth-db mvp_auth_sample.db --assignment-demo --frontend frontend/dist --cert path/to/local-cert.pem --key path/to/local-key.pem
```

Open `https://127.0.0.1:8443` and sign in as the administrator. In **Assign a sample task**, choose the sample open case and sample surveyor, enter a future deadline, and select **Assign sample task**. The case and task lists refresh. For an IT Support account, an administrator must explicitly assign its user, the sample open case and sample surveyor to the same scope before assignment.

The API checks HTTPS, origin, CSRF, an active session and the shared scope. It uses the authenticated account ID for the assignment and event, and rejects duplicate assignments. These checks have isolated automated coverage; a browser-level test and independent security review remain outstanding. Existing operational routes remain held, and no migration or deployment has occurred. Stage 2 security and Stage 3 operational registration and assignment are still incomplete.
