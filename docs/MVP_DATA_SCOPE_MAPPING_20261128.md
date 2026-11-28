# MVP data and scope mapping — review draft

This document describes a proposed mapping, not a migration. It was prepared
from SQLite schema metadata and source code without reading record values,
connecting to Atlas, or changing either database. The signed-in Atlas service is
a synthetic localhost preview. Its `reference_review` records are examples,
not results produced by the legacy reconciliation engine.

## Ownership and boundaries

| Dataset | Authority / source | Proposed MVP treatment |
| --- | --- | --- |
| GIS source assets and geometry | ArcGIS source layer; confirm organizational owner | Preserve source identifiers and provenance. Do not write back or treat a MongoDB copy as authoritative. |
| Engineering submissions and QC | Existing EEP-SEMS `submissions`; confirm EEP process owner | Store the full reviewed record in an operational `assets` collection after approval; keep original QC and review states. |
| Cases, staff, tasks, events | Existing `sems_dispatch_*`; confirm field-operations owner | Preserve IDs and links; retain historical events and mark legacy actor attribution unverified. |
| Addis reference inventory | `addis_power_reference.db`, imported reference material | Read-only, **UNVERIFIED**. Preserve source metadata and original values; do not promote to verified assets. |
| Draft substations, bays and links | Existing `sems_*_registry` tables | Keep their draft status and provenance. They are not automatically authoritative reference records. |
| Access, account and audit records | Prototype auth stores; future identity owner to be designated | Provision approved users and grants separately; preserve audit evidence. Do not copy active sessions or assume hashes are portable. |

## Source-to-target mapping

Collection names below are candidates for a separate operational design, not
permission to create collections or copy data. Fields must be retained even if
the current preview API does not display them.

| Source table | Candidate destination and identity | Required relationships and unresolved details |
| --- | --- | --- |
| `submissions` | `assets`, stable source `id` | Preserve asset code, type, substation/bay text, voltage, coordinates, status, `issues`, `review_status`, and both timestamps. Preview projection omits issues, review status and update time. |
| `arcgis_imports` | `arcgis_imports`, composite `(source_layer, source_oid)` | Preserve submission ID, global ID, source hash, source edit time and import/last-seen times. Confirm layer identity and source change handling. |
| `arcgis_sync_conflicts` | `arcgis_sync_conflicts`, composite `(source_layer, source_oid)` | Preserve submission ID, hash and detection time; define conflict resolution without overwriting ArcGIS. |
| `audit_events` | `asset_audit_events`, source `id` | Preserve event type, actor text, comment, before/after JSON and timestamp. Legacy actor text is not proof of identity. |
| `sems_dispatch_cases` | `cases`, `case_id` | Preserve `submission_id`, source global ID/layer, rule code, category, priority, state and timestamps. Preserve uniqueness of `(submission_id, rule_code)`. Preview projection omits source IDs. |
| `sems_dispatch_staff` | `staff`, `staff_id` | Preserve name, role, team, active flag and created time. **The inspected source table has no phone column**; do not fabricate phone values. Collect approved contact details separately if required. |
| `sems_dispatch_tasks` | `tasks`, `task_id` | Preserve `case_id`, `surveyor_id`, assignment actor, assigned/due/updated times, state and response channel. Review the source's unique case constraint and legacy actor attribution. |
| `sems_dispatch_events` | `case_events`, `event_id` | Preserve case/task IDs, actor text, event type, note, evidence reference and event time. References are not attachments or verified evidence. |
| `sems_substation_registry` | `draft_substations`, `substation_guid` | Preserve unique source code/name, region, DRAFT status, provenance and timestamp. Scope cannot be inferred from the name alone. |
| `sems_bay_registry` | `draft_bays`, `bay_guid` | Preserve parent `substation_guid`, bay code/type, voltage, status and timestamp. Preserve `(substation_guid, bay_code)` uniqueness. |
| `sems_asset_registry_links` | `draft_asset_bay_links`, `submission_id` | Preserve bay link, DRAFT status and timestamp; check the submission and bay exist. This is separate from asset-to-asset links. |
| `sems_asset_relationships` | `asset_relationships`, `relationship_guid` | Preserve both asset IDs, type, DRAFT verification state and timestamp. Verify both endpoints and their source identity. |
| `ref_substations` | Candidate `reference_substations`, `source_row` plus source version | Preserve GUID, name, region, coordinates, original `source_json` and import status. The source GUID is unique in the inspected schema. |
| `ref_towers` | Candidate `reference_towers`, `source_row` plus source version | Preserve barcode, tower/line identifiers, endpoint references, coordinates, `source_json` and import status. Barcode is not unique in the inspected schema. |
| `ref_lines` | Candidate `reference_lines`, `ref_line_key` plus source version | Preserve name, inferred tower count, endpoint IDs, `source_json` and import status. Endpoint values must not be treated as verified connections. |
| `import_exceptions` | Candidate `reference_findings`, source `id` plus source version | Preserve entity type, source row, field, code, severity, observed value and explanation. Findings alone must not trigger dispatch. |
| `source_meta` | Candidate `reference_sources`, source version | Preserve source identity, checksum, import policy and original metadata. Do not infer source ownership from filenames. |

The legacy `sems_reference_evidence` table is created by the governance module
when its setup runs; it was **not present in the inspected operational schema**.
If found in another approved source, preserve evidence ID, target type and ID,
type, reference, description, submitter text, timestamp and pending state.
Evidence is a reference string in the existing design, not proof that a file is
available or verified.

## Access mapping for the two roles

The existing decision is that IT Support works within an assigned team or
region. The following is the current preview rule, proposed as the baseline for
review—not a claim that real EEP assignments already exist:

| Record | Administrator | IT Support |
| --- | --- | --- |
| Account / scope grants | Manage | No administration access |
| Case | All permitted by organizational policy | Case has an explicit link to a granted team/region |
| Surveyor | All permitted by organizational policy | Surveyor has an explicit link to a granted team/region |
| Task | All permitted by organizational policy | Case and surveyor share at least one scope granted to the user |
| Asset | All permitted by organizational policy | Linked to a case in a granted scope; assets without such a case remain inaccessible |
| Asset-to-asset relationship | All permitted by organizational policy | **Both** endpoints must be accessible |
| Case history / case evidence reference | All permitted by organizational policy | Parent case must be accessible; do not claim legacy actors are verified |
| Addis references, findings and reconciliation candidates | Await reference-access policy | **Unmapped references remain inaccessible**; no automatic access from region names, coordinate proximity or text matches |

The current synthetic `reference_review` model attaches each sample row to one
case-linked asset. It does not establish a real source-record-to-scope mapping
and must not be used to infer rights over all references or all line endpoints.
For the real dataset, define explicit, reviewed links and the visibility rule
for lines spanning multiple teams or regions. Multi-asset relationships require
an approved rule covering every linked asset; the conservative preview rule
requires both endpoints to be accessible.

## Technical decisions before a migration

1. Assign EEP owners for each dataset and confirm which source rows and fields
   can be copied, retained or excluded. Identify a separately controlled target.
2. Design reviewed source-to-scope links, including assets without cases,
   standalone reference rows, multi-region lines, unassigned cases and scope
   changes. Do not fill gaps using guesses or assign global support access.
3. Preserve source IDs and identity namespaces; check duplicates, absent
   references, unique constraints and unresolved links before any cutover.
4. Define timestamp conversion: inspect each source format and timezone, retain
   originals where ambiguous, and do not silently assume UTC. Convert validated
   values to BSON dates only with documented rules.
5. Map QC, review and task states without transforming candidates into approvals.
   Decide the policy for evidence access and verified actor identities. Engineering
   verification stays disabled until reviewers are designated.
6. Design indexes, atomic updates, pagination, audit retention and restore
   procedures for the final workload. Preview indexes and synthetic fixtures
   are not a production schema or performance guarantee.
7. Test a repeatable conversion with synthetic fixtures first; compare counts,
   keys, source fields, relationships, scope decisions and exceptions. Rehearse
   backup/restore and rollback before any separately authorized real transfer.

No migration, source edits, ArcGIS synchronization, operational write enablement
or deployment is authorized or performed by this document. Obtain the required
EEP data-owner and operational approvals before those separate actions.
