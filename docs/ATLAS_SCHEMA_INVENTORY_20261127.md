# Atlas conversion: schema inventory

The current operational SQLite schema has 12 application tables: submissions,
ArcGIS imports and conflicts, audit events, asset and registry relationships,
substations and bays, and dispatch cases, staff, tasks, and events. The Addis
reference SQLite schema has five tables: source metadata, substations, towers,
lines, and import exceptions. These counts describe structure only.

The Atlas preview already implements sample accounts, scopes, assets, cases,
surveyors, tasks, and events. It is a separate test application: this does not
mean the SQLite application or all its fields have been migrated.

Run the schema-only inventory locally, specifying an existing database:

```powershell
backend\.venv\Scripts\python.exe tools\sqlite_atlas_inventory.py backend\eep_sems.db
backend\.venv\Scripts\python.exe tools\sqlite_atlas_inventory.py backend\addis_power_reference.db
```

The command opens SQLite in read-only mode and emits table, column, foreign key,
and index structure. It does not read record values, include SQL default values,
connect to Atlas, copy a database, or generate a migration. Review schema names
before sharing the output; even metadata may be sensitive. Expression index
entries may have no column name, so review the source schema when designing
their Atlas equivalents. Virtual tables, triggers, views, constraints, data
types, and application-level relationships also need separate review.

Next, design and test collection mappings for each module and its authorization,
indexes, audit records, and reconciliation. Do this with synthetic data in the
isolated test database first. ArcGIS remains authoritative, and Addis records
remain unverified. Follow the approval and cutover gates in
`ATLAS_MIGRATION_REVIEW_PLAN.md` before transferring any real records.
