# Stage 2: agreed scope and opt-in staging hold

## User decisions

- IT Support access to surveyors and tasks must be restricted to the user's assigned region or team.
- Engineering verification and acceptance remain disabled until EEP designates reviewers.
- The user approved the Stage 1 review direction; independent security review is still outstanding.

The existing dispatch staff `team` field and demo actor names are not a verified identity-to-scope mapping. No operational access is granted from those fields. A server-controlled mapping, object-level filtering and negative cross-scope tests must be implemented before scoped access is enabled.

## Opt-in staging behavior

An explicitly configured `EEP_STAGE2_HOLD=1` is captured when `staging_security` is imported. In this mode the application registers the staging HTTP hold, skips its own import-time and startup schema initialization, and does not start the ArcGIS poller. The hold blocks operational routes, including GET routes with known side effects. Existing application behavior remains the default when this opt-in is absent.

The application does not automatically mount the local-authentication prototype or provide a production login. In staging, authentication endpoints return unavailable unless a separate test attaches that prototype; operational routes remain held. This flag is a development/testing control, not an approval to start, deploy or modify operational systems.

## Verification and remaining work

`test_stage2_startup_isolated.py` copies only source into a temporary directory, creates a synthetic SQLite fixture, enables the staging hold and demo-write switch in a child process, and confirms that import, startup, held requests and shutdown do not alter the fixture. It also checks that the ArcGIS poller does not start and mocks ArcGIS HTTP requests. `test_stage2_real_app_isolated.py` checks the actual OpenAPI route/method inventory under the hold. No `.env`, operational database or ArcGIS data is copied.

Stage 2 is not complete: the opt-in hold has not been deployed or independently reviewed; role and record scope are not enforced by operational routes; existing operational startup and read-side behavior remains when staging is not enabled; security review, authorization design, full integration and production-safe schema migration remain outstanding. Before an operational migration or deployment, prepare a reviewed plan and verified backup/restore evidence and obtain the user's explicit approval.
