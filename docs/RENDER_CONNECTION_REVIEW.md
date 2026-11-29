# Render connection: preparation

The authenticated Vercel frontend currently uses both `/auth/...` and `/api/...` on its own origin. Both paths need to reach a hosted backend; proxying only `/api` will leave sign-in broken. The stable Vercel origin and Render service URL must be configured explicitly after they exist.

The Atlas dashboard uses `create_atlas_test_app` in `backend/atlas_preview_http.py`. It enforces a loopback HTTPS origin and a `127.0.0.1` host, and its launcher deliberately binds to loopback. It must not be started directly as an internet-facing Render service. The separate `backend/main.py` is not a replacement for that authenticated Atlas preview: it has different routers and dependencies and includes legacy operational functionality.

Before connecting real records, implement and test a hosted boundary that keeps role and object authorization, secure cookies, exact origin and CSRF checks, trusted proxy handling, login abuse controls and no-store behavior. Do not enable the local sample option that bypasses per-account login limits. Provide a separate health endpoint and read MongoDB credentials from Render's secret settings, never from frontend build variables. The existing test namespace contains unverified reference records and must not be treated as synthetic-only data.

Verification should cover both roles, anonymous and wrong-origin requests, rejected cross-scope access, sign-in, logout, cookie handling through Vercel's proxy, rate limiting, API and database failures, and availability after restart. Keep engineering verification and ArcGIS synchronization disabled. The existing preview does not establish production readiness.

## Hosted MVP prototype

`backend/render_mvp.py` is a separate, fail-closed hosted entry point. It requires an already initialized namespace in `eep_sems_mvp_test`, does not initialize or migrate data, and does not enable preview dispatch writes. Login retains the account-level limit. The HTTP app requires one exact `https://<name>.vercel.app` origin and one exact `*.onrender.com` service host. The original local-only entry point remains unchanged.

The intended Render root directory is `backend`; the build command is `pip install -r requirements-render-mvp.txt` and the start command is `python render_mvp.py`. Render provides `PORT` and `RENDER_EXTERNAL_HOSTNAME`. Set `EEP_ATLAS_DATABASE`, `EEP_ATLAS_NAMESPACE`, `EEP_FRONTEND_ORIGIN`, and exactly one of `EEP_ATLAS_URI` or `MONGODB_URI` through Render's environment settings. Never place the URI in Git or a frontend variable.

The user-provided frontend address for initial testing is `https://frontend-opal-two-4zvpqbz30c.vercel.app` (without a trailing slash). Use this exact value for `EEP_FRONTEND_ORIGIN` if testing that address. It may be a deployment-specific URL; confirm the project production domain in Vercel before relying on it across redeploys. If the domain changes, update the origin in Render as well.

The hosted app instead requires a shared `EEP_PROXY_SECRET`: exactly 64 lowercase hexadecimal characters, generated using a cryptographically secure random generator. Configure the same value as a private runtime environment variable in Render and Vercel, never as a `VITE_` variable. Render rejects requests without the secret; Uvicorn does not trust forwarded headers. The secret authenticates the server-side bridge, not the user: the backend still checks login, scope, origin and CSRF. The origin remains restricted to a single Vercel hostname, not rotating preview URLs or custom domains.

Vercel's server-side bridge handles both `/auth/:path*` and `/api/:path*`. Configure `EEP_RENDER_URL` in Vercel to the Render HTTPS origin after it is known. The bridge forwards only selected request headers, limits request bodies, does not follow redirects, and passes session cookies back. Real end-to-end testing requires a suitable test environment and role-scoped accounts. The implementation has only been tested locally with mocks; it is not production-ready.

Do not use the older direct-rewrite helper with the shared-secret bridge: direct rewrites cannot add the server-side secret.

No Render deployment, data migration, or public backend connection has been performed by this preparation.
