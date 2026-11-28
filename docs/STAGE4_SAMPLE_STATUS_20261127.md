# Stage 4 sample task status update

The disposable local MVP supports assigning an existing sample case to a sample surveyor, then recording acknowledgment, work start and evidence submission. An in-progress task can be put on hold and resumed; assigned, acknowledged, in-progress or on-hold tasks can be cancelled. Holding, resuming and cancelling require a reason, recorded against the signed-in account. Cancellation is terminal. Cancelled tasks are excluded from the overdue filter. These actions record reports by the operator; they do not assert that a surveyor signed in.

The server checks the active session, scope, CSRF, origin and permitted transition. Case status, task status and the audit event update together. Engineering verification, return for engineering rework, acceptance and closure are disabled pending reviewer designation. The workflow runs only in the disposable local sample mode; it is not registered as an operational write API.

Stage 4 is not yet complete for operational use. Secure operational task creation and writes, EEP verification of scope ownership, engineering reviewer designation, independent security review, browser end-to-end tests and a reviewed rollout remain outstanding. Existing SQLite and ArcGIS data were not modified and no migration or deployment was performed.
