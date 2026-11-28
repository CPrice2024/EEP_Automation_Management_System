# Atlas preview scope review

The synthetic Atlas preview uses explicit team or region grants. This review
hardens the preview's readers and sample dispatch against malformed mapping
identifiers; it does not make the service production-ready.

MongoDB queries using `$in: [null]` can match missing fields. Scope grants,
case links, surveyor links and case-to-asset identifiers are therefore filtered
to nonempty strings before they are used in scope queries. Empty or malformed
grants deny access; malformed subject identifiers produce no match. The same
filter is used before sample dispatch checks case and surveyor scope.

On 2026-11-28, a read-only Atlas `ping` succeeded using the locally configured
dedicated test database settings. A ping verifies connectivity only; it does
not verify application sign-in, records, transactions, persistence, restore,
authorization against actual Atlas records, or a running preview. No database
records were created or changed by this check.

The automated tests exercise malformed IDs, access rules and the Atlas HTTP
boundary with synthetic records and mocked database calls. They also cover the
disposable local preview with temporary data. They do not establish that real
EEP records have correct scope mappings or that the legacy modules are migrated.
Before operational use, complete the reviewed data mapping, real-data access
policy, organizational authentication, full Atlas integration, backup/restore
testing, and EEP review described in `MVP_DATA_SCOPE_MAPPING_20261128.md`.
