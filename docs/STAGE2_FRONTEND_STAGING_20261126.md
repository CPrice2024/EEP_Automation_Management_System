# Stage 2 staging interface and remaining work

The opt-in Stage 2 frontend provides local sign-in, account activation and recovery, password changes, administrator account and scope management, and read-only case and surveyor views. Administrators explicitly map users and records to approved regions or teams; IT Support access is restricted to those mappings. Engineering verification and acceptance remain disabled in staging pending EEP designation of reviewers. The interface requires HTTPS and uses the staging authentication and scoped-dispatch endpoints.

Set `VITE_EEP_STAGE2=1` at frontend build time to select this interface. The backend staging hold separately requires `EEP_STAGE2_HOLD=1`, an existing separate authentication database specified by `EEP_STAGE2_AUTH_DB`, and the allowed HTTPS origin specified by `EEP_STAGE2_ORIGIN`. A same-origin HTTPS reverse proxy must correctly route the authentication and secure-dispatch paths and preserve the trusted HTTPS scheme. These settings are a staging design, not deployment instructions or authorization to operate on real data.

Validation: the isolated backend suite passed 64 tests with synthetic databases. Both the staging and default frontend builds passed; frontend lint passed with warnings, including existing warnings and two in the staging interface. No browser-level, deployed HTTPS, or real EEP data test has been performed. No operational migrations, deployments, or ArcGIS writes were performed.

Stage 2 is not yet complete for operational use:

1. Extend and verify authenticated, role- and object-scoped access for the remaining operational features and writes without removing existing functionality; the staging hold currently blocks these routes.
2. Have EEP verify region/team ownership and record mappings, and designate engineering reviewers before engineering approval can be enabled.
3. Complete audit, abuse protection and independent security review, and verify browser end-to-end flows and HTTPS reverse-proxy behavior.
4. Prepare and review versioned migration and rollback procedures, verified backups and restore testing. Obtain the separately requested approval before applying any migration or deploying.

The default application remains unauthenticated and must not be considered production-ready. Staging uses synthetic data until the necessary operational approvals and safeguards are in place.
