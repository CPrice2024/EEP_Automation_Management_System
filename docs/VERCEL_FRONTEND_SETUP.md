# Vercel frontend setup

This prepares the authenticated React interface for a Vercel build. It does not deploy the backend or connect the interface to live data.

In Vercel, import the GitHub repository and select `frontend` as the project root. The checked-in `frontend/vercel.json` selects the Vite build and the authenticated interface. Keep database credentials and ArcGIS tokens out of Vercel frontend variables: Vite variables are included in the browser bundle.

The interface uses same-origin `/api/...` requests and secure session cookies. The existing Atlas test server only accepts local HTTPS requests from `127.0.0.1` and cannot serve a Vercel site. Do not expose or weaken that test server. A separate hosted backend, an appropriate same-origin API proxy, and origin, cookie and CSRF configuration must be designed and tested before sign-in or database-backed features can work on Vercel.

Linking GitHub can trigger deployments. Review the Vercel project visibility and deployment settings before enabling it. Verify authentication, role boundaries, API connectivity, and logout against an appropriate test environment before any wider access. The current staging preview is not a production deployment.
