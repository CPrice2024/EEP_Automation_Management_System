# Stage 2 staging hold

`local_auth.staging_hold.StagingOperationalHold` is a test-only ASGI boundary. It permits only an explicit set of local-authentication methods over an HTTPS ASGI scope and holds every other HTTP route. The underlying prototype still performs its own session, role, origin and CSRF checks. WebSockets are denied.

The hold is not mounted on the operational application. It does not prevent `main.py` import-time initialization, lifespan database changes or ArcGIS polling. It does not establish record-level access or make the application production-ready. Root-path deployments and reverse-proxy HTTPS handling require an explicit reviewed design. Do not deploy it or mount it against operational data on the basis of these tests.

The user's approval of the Stage 1 direction is recorded in the conversation. An independent security review and operational migration approval remain separate gates.
