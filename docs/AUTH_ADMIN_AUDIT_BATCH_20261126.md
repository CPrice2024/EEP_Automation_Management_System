# Isolated account administration and audit batch

The prototype router exposes paginated account summaries and two separate security-event streams to authenticated ADMIN users only. Account responses omit password hashes; audit and account responses use `Cache-Control: no-store`. Anonymous and IT_SUPPORT requests are denied by tests. These are prototype endpoints and are not registered with the operational app.

Failed login attempts that reach password verification now add a generic `UNAUTHENTICATED` event without recording a submitted username, password or token. Attempts rejected by the rate limit and other authorization denials are not yet comprehensively audited. The event storage is neither unified nor protected against tampering and has no approved retention policy.

All 45 backend unit tests passed against temporary databases after these changes. Before operational integration: complete security and audit design, object-level access, abuse controls, administrator recovery, full integration tests and independent review. Prepare a versioned migration and backup/restore rehearsal for approval; no operational schema change is authorized by this document.
