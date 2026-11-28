# EEP-SEMS acceptance test matrix

1. Unknown user cannot fetch /api/submissions or any /api/reference-addis data.
2. Forged/expired/wrong issuer/wrong audience JWT rejected.
3. Surveyor A cannot fetch or modify Surveyor B's dispatch case.
4. Supervisor can assign only allowed region/team; cannot impersonate surveyor.
5. Engineering reviewer cannot approve own field correction; source record version checked.
6. Unverified BAY-02 cannot produce ACCEPTANCE_READY.
7. Duplicate tower barcode candidates remain ambiguous, never merged silently.
8. Invalid GPS or missing coordinates remains in unmapped list; never fake geographic location.
9. Tower with unknown destination station not marked absent from EEP nationally.
10. Repeat Survey123 sync is idempotent; source edits trigger re-QC and pending-review not silent approval.
11. Version conflict during ArcGIS write-back fails safely and records audit.
12. Dispatch ACK → correction evidence → independent verification → closure timeline preserved.
13. Stop and restore from backup in isolated environment; record RTO/RPO.
14. Verify no secrets or private tokens in logs, exports or frontend bundle.
15. Test live ArcGIS layer pagination, token expiry, rate limiting, and service outages.

**No case is considered passed without actual evidence and the reviewer name/date.**
