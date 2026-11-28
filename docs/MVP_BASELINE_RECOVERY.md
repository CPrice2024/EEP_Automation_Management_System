# MVP baseline and recovery

The local MVP is a temporary sample preview. Its accounts and changes are intentionally discarded when it stops. This rehearsal checks a backup and restore using synthetic SQLite data only; it does not back up or restore EEP data.

## Rehearse safely

From the project root in PowerShell:

```powershell
backend\.venv\Scripts\python.exe -B tests\mvp_recovery_rehearsal.py
```

The script creates a private temporary sample database, makes a SQLite backup, restores that backup to another temporary file, checks SQLite integrity and confirms the sample records. The temporary files are removed after the rehearsal. It never opens a project database.

## Database inventory to confirm with EEP

| Store | Purpose | Ownership/status |
| --- | --- | --- |
| `backend/eep_sems.db` | Application records used by the existing backend. | Operational data owner and backup schedule need confirmation. |
| `backend/addis_power_reference.db` | Read-only Addis reference database. | Unverified reference; owner and provenance need confirmation. |
| `backend/*backup*.db` and dated database snapshots | Historical database backups. | Preserve them; do not assume any has been tested or is current. |
| Staging authentication database | Accounts and access scopes, configured separately through `EEP_STAGE2_AUTH_DB`. | Locate and assign an owner for any non-disposable environment. The local preview uses a temporary database. |
| ArcGIS services | Authoritative GIS source assets. | EEP must identify service owners and use its approved GIS backup process. |

## Create and rehearse a SQLite backup

`tools/mvp_sqlite_recovery.py` copies one explicitly selected SQLite database using SQLite's backup API, checks integrity, and refuses to overwrite a destination. Give it paths in approved protected storage and ensure the destination directory already exists. To rehearse recovery, run the same command again with the backup as source and a **new isolated** destination. Do not use an existing operational database as the destination.

```powershell
backend\.venv\Scripts\python.exe -B tools\mvp_sqlite_recovery.py <source-database> <new-backup-file>
backend\.venv\Scripts\python.exe -B tools\mvp_sqlite_recovery.py <new-backup-file> <new-isolated-restore-file>
```

Replace each placeholder with a quoted path. If a copy fails after creating a destination, it may leave an incomplete file for manual review; choose a new name for the next attempt. Checks confirm SQLite integrity, not that the database is the correct one or that application workflows work. Check representative records and workflows in an isolated environment. Snapshots of multiple databases are taken separately and do not guarantee cross-database consistency; coordinate a quiescent point if those databases must match. This tool does not encrypt backups or copy secrets, source code, ArcGIS data, or dependencies.

## Before using real records

1. Identify and document the owner and location of each operational database, authentication store, configuration, and ArcGIS service. ArcGIS remains authoritative for GIS assets; the Addis reference data is unverified.
2. Agree on backup frequency, encrypted storage, access restrictions, retention, and who is responsible for checking backups. Keep secrets separate and do not place them in an ordinary source archive.
3. Prepare a complete source and dependency backup and a consistent SQLite backup for every relevant database. `backup_project.ps1` backs up the primary database and only selected source files; it is not a complete project backup.
4. Restore a backup into an isolated location, verify integrity and representative records and workflows, and record the result and recovery time. Never restore over an existing database as a test.
5. Review and obtain the required authorization before using real data, applying migrations, or deploying. Retest recovery whenever the database or operational setup changes.

## Baseline limitations

`route_inventory.py` performs static analysis without starting FastAPI. It is a starting point, not proof of complete route coverage or authorization. Some GET requests and application startup can initialize SQLite tables; avoid importing or starting the operational application against real data for a read-only inventory. The default operational app is not yet fully authenticated. Engineering approval and operational writes remain held in the sample preview.
