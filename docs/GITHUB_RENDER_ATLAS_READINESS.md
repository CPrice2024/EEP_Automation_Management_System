# GitHub, Render, and MongoDB Atlas readiness

GitHub hosts source code, MongoDB Atlas stores the data, and Render would run
the application. Keep the Atlas connection string and all other credentials in
Render environment variables, never in the frontend bundle or GitHub. The
React application should talk to FastAPI; FastAPI talks to Atlas.

## Current state

The Atlas-backed service is an isolated HTTPS loopback test preview. It accepts
only local origins and uses synthetic namespaces in the dedicated test
database. It is not a Render service and must not be exposed publicly by
disabling its local transport checks. The main FastAPI application still uses
SQLite, including startup initialization and legacy routers. Several features
are not available in the Atlas preview. A Git repository was not present when
this document was created; no GitHub repository or Render service was created.

## Before publishing code

1. Identify the GitHub repository and intended visibility. Review all files to
   include, especially installer packages, historical source copies, sample
   data, and documents. `.gitignore` is a safety aid, not a secret scanner;
   it cannot remove files already tracked or secrets in history.
2. Run a secret scan and inspect the staged file list and changes before the
   first commit. Never commit `.env` files, SQLite databases, keys, backups,
   generated credentials, or private EEP data. Use placeholders in examples.
3. If a credential has already been exposed, rotate it with its provider. Do
   not paste secrets into chat, issue trackers, or GitHub.

## Work required for an Atlas-backed hosted application

1. Define which features and data belong in the first hosted MVP, then finish
   their Atlas repositories and server-enforced role/scope controls. Preserve
   audit identity and existing ownership: ArcGIS remains the GIS authority;
   Addis references are unverified.
2. Create a separately reviewed server entry point for Render, with validated
   HTTPS proxy/origin handling, secure sessions, CSRF protection, access
   controls, rate limiting, lifecycle management, and health checks. Do not
   expose the localhost-only preview or unprotected legacy write routes.
3. Supply complete, pinned backend dependencies and a reproducible frontend
   build. Decide whether the same backend serves the frontend or a separate
   static site does; configure the API origin and cookie policy accordingly.
4. Create an appropriately scoped Atlas database user and network access for
   the chosen hosting setup. Store credentials in the hosting environment.
   Establish backup/restore and test both roles, concurrency, failure recovery,
   and the complete workflows with synthetic data.
5. Review real-data ownership and transfer rules, mapping, reconciliation,
   backup, cutover and rollback before any migration. Obtain EEP authorization
   and follow `ATLAS_MIGRATION_REVIEW_PLAN.md`.

Render web services bind on `0.0.0.0` using Render's `PORT` variable, but this
alone does not make the present app deployable. See Render's official
[FastAPI guide](https://render.com/docs/deploy-fastapi) and
[environment-variable guide](https://render.com/docs/configure-environment-variables).
No deployment or data migration is performed by this document.
