# Source-of-truth and write-back contract

- ArcGIS Enterprise (or approved Esri service): authoritative asset geometry, engineering identifiers, asset relationships; UUID/GlobalID and edit revision tracked.
- Addis reference workbook: immutable snapshot, provenance+SHA256, UNVERIFIED and NEVER used to auto-approve or overwrite source records.
- EEP-SEMS: QC findings, versioned rule results, dispatch cases, evidence references, reviewer decisions and audit events.
- All match suggestions are evidence candidates, not automatic asset merges. Review duplicate barcodes before linking.
- Reference gaps imply DESK_REVIEW unless surveyor field observation is actually required.
- Before future writes: check fresh ArcGIS source revision; require independent authorized reviewer and idempotency key; retain before/after snapshot and decision reason; use least-privilege service accounts.
- Production launch requires endpoint- and record-level RBAC, no STAGE10_DEMO_WRITES, HTTPS, backup/restore test, and UAT.
