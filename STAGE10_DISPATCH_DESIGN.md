# Stage 10 proposal — Surveyor Accountability & Dispatch Control

The next module should not be built as another GIS dashboard. ArcGIS already owns geometry and maps. The added value is a controlled **issue → responsible person → task → response → evidence → verification** workflow.

## Core data model (proposed, not yet implemented)

| Entity | Fields | Principle |
|---|---|---|
| `sems_staff` | `staff_id`, `name`, `role`, `team_id`, `active` | Person responsible; least-privilege login later |
| `sems_asset_responsibility` | `source_layer`, `asset_globalid`, `staff_id`, `responsibility_type`, `effective_from`, `effective_to` | Attribution is time-bound; one asset may have multiple responsibility roles |
| `sems_qc_cases` | `case_id`, `asset_globalid`, `rule_code`, `severity`, `opened_at`, `status`, `rule_version` | Stable issue identity across runs; avoid duplicate tasks |
| `sems_dispatch_tasks` | `task_id`, `case_id`, `assigned_to`, `assigned_by`, `assigned_at`, `due_at`, `status`, `priority`, `zone_id` | Explicit ownership and due dates; assignment must be authenticated |
| `sems_task_events` | `event_id`, `task_id`, `actor_id`, `event_type`, `timestamp`, `comment` | Append-only events for accountability |
| `sems_response_evidence` | `evidence_id`, `task_id`, `arcgis_attachment_id`, `file_hash`, `received_at`, `response_type` | Keep attachments in controlled storage; reference them from tasks |
| `sems_task_verifications` | `task_id`, `verifier_id`, `decision`, `verified_at`, `comment` | Independent engineer closes task after evidence check |

## Workflow

1. Stage 9 QC opens/updates a case for a **specific source GlobalID + rule + rule version**.
2. Determine responsible surveyor from explicit responsibility history, not inferred proximity alone.
3. Dispatch manager assigns task to named surveyor with due time, response channel and priority.
4. Surveyor acknowledges (`ACKNOWLEDGED`), accepts (`IN_PROGRESS`), and submits corrected Survey123/Field Maps source and evidence (`SUBMITTED_FOR_VERIFICATION`).
5. Sync and QC re-run; independent reviewer verifies and closes (`VERIFIED_CLOSED`) or returns (`REWORK_REQUIRED`).
6. An overdue escalation rule notifies supervisor and records the action; dispatch is not an automatic edit to ArcGIS.

## Distinguish ownership roles

- `CAPTURED_BY`: person who submitted original record.
- `DATA_STEWARD`: person responsible for quality and domain consistency.
- `FIELD_ASSIGNEE`: person assigned to visit or correct the record.
- `TECHNICAL_VERIFIER`: qualified engineer verifying evidence and QC.
- `APPROVER`: authorized decision maker for acceptance.

## Dispatch management dashboard: operational fields

Workload by surveyor, tasks waiting for acknowledgement, overdue tasks, median response/closure time, repeat corrections, SLA attainment, blocked references vs field revisits, task locations on an ArcGIS web map. Avoid ranking individuals without accounting for task difficulty and connectivity constraints.

## Proposed response methods

- App acknowledgment through authenticated portal (primary).
- ArcGIS Field Maps / Survey123 correction linked by GlobalID (source of truth).
- Optional SMS/email/Telegram notifications: notification only; no sensitive asset payload in messaging; use verified organizational policy.
- Offline surveyor access needs explicit synchronization / conflict strategy.

## Security and production gates

- No task assignments or formal acceptance decisions until authenticated roles, audit events, and access rules are implemented.
- Roles must match EEP organizational policy. Never infer an asset's official ownership from the last editor alone.
- Retain field staff identifiers only as required, define data retention and audit scope.
- Handle asset identity by ArcGIS GlobalID, not mutable asset name or map feature ID.
- Store approval basis, source revision/last edit timestamp, evidence checks and rule version.
- Stage 9 field revisit CSV is a **candidate** queue, not dispatched work or GPS route.
