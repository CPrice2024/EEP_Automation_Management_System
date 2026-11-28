# Atlas migration review plan

This is a preparation document, not a migration instruction. No existing data
is moved by the test launcher. ArcGIS remains authoritative for GIS assets and
the Addis reference database remains unverified and read-only.

## Candidate mapping for review

| Existing source | Candidate Atlas destination | Review before any transfer |
| --- | --- | --- |
| `submissions` | `assets` | Preserve source IDs, provenance, QC status and coordinates; standardize UTC dates. |
| `sems_dispatch_cases` | `cases` | Preserve case IDs, submission links, categories, status and history. |
| `sems_dispatch_staff` | `staff` | Preserve surveyor IDs, contact fields and active state; validate ownership. |
| `sems_dispatch_tasks` | `tasks` | Preserve IDs and both case/surveyor links; store due dates as BSON UTC dates. |
| `sems_dispatch_events` | `case_events` | Preserve chronological history and mark legacy actor names unverified. |
| `sems_substation_registry`, `sems_bay_registry`, `sems_asset_relationships`, `sems_asset_registry_links` | Not designed | Define relationship model, referential checks and reconciliation first. |
| `arcgis_imports`, `arcgis_sync_conflicts` | Not designed | Define source ownership and conflict handling; no ArcGIS write-back. |
| `audit_events` | Not designed | Preserve existing audit history and attribution; do not relabel legacy actors as verified. |
| Addis `ref_substations`, `ref_towers`, `ref_lines`, `import_exceptions`, `source_meta` | Remain in source for now | Confirm stewardship and maintain unverified reference status. |
| Existing authentication and scope stores | Not mapped | Decide approved account provisioning and scope assignments; do not copy active sessions or assume password hash compatibility. |

The named Atlas test preview is synthetic and does not contain a reviewed
representation of all source fields. Its access controls and indexes require
further testing before any operational adoption.

## Review and verification gates

1. Identify the authoritative source and owner of every dataset and approve the
   complete field mapping, IDs, date formats, indexes and access scopes.
2. Take and verify consistent backups of each source, target configuration and
   audit history. Rehearse restore on isolated copies.
3. Implement a repeatable test migration to a separate target. Verify record
   counts, IDs, relationships, status values, coordinates and source checksums;
   reconcile every exception without changing source records.
4. Test both roles, audit attribution, recovery, concurrency, backup and restore
   with synthetic and separately authorized representative data. Confirm
   engineering reviewers and approvals separately.
5. Agree on a cutover window, read/write freeze, owner, rollback criteria and
   post-cutover reconciliation. Obtain explicit EEP approval before migrating
   real records, enabling operational writes or deploying.

Rollback must restore the verified source/target backups and previous application
configuration, account for any writes made after cutover, and reconcile with the
authoritative ArcGIS source. No rollback has been rehearsed by this document.
