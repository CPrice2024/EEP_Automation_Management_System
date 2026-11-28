# Stage 4 task management: sample MVP

The disposable local assignment preview also allows an authenticated operator to record sample task acknowledgment, work start and submission for review. Submission requires an evidence reference. The displayed status and case history update after each action. These are reports recorded by the signed-in operator; they do not establish a surveyor login or imply engineering approval.

Use the instructions in `MVP_SAMPLE_ASSIGNMENT_20261126.md` to start the disposable preview. In the surveyor task list, use the available progress button. Actions are limited to `ASSIGNED → ACKNOWLEDGED → IN_PROGRESS → SUBMITTED_FOR_VERIFICATION`. Engineering verification, acceptance and closure are disabled.

The preview validates sessions, origin, CSRF, the shared case-and-surveyor scope, current task status and evidence. It records the authenticated user ID and performs task, case and event writes in one test transaction. Unauthorized updates and failed transactions leave the sample unchanged. The feature is not mounted in the normal backend or default read-only preview. The temporary dataset is discarded when the preview stops.

This is a Stage 4 sample, not completion of the operational workflow. The system still requires operational authentication and authorization, migration and backup review, independent security review and browser/end-to-end tests. No real data migration or deployment has been performed.
