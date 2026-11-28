# Stage 2 scoped task register update

The staging-only task register reads dispatch tasks through the authenticated secure-dispatch router. An IT Support account can see a task only when a single explicitly assigned scope covers both its case and surveyor. Administrators can see all tasks. The response identifies historic assignment actors as unverified. Operational data is opened read-only. Legacy dispatch writes and engineering decisions remain held.

Synthetic tests cover missing credentials, role-header forgery, intersecting and mismatched scopes, immediate scope revocation, pagination, administrator visibility and unchanged source data. The copied real application integration test exercises the endpoint through the staging hold. The frontend staging and default builds passed; lint passed with warnings. Browser tests and real organizational assignments remain outstanding.

This does not complete Stage 2: other operational routes and writes still require authenticated object-level controls, verified actor audit, and security and end-to-end review. The default application remains unauthenticated. EEP must verify access mappings, and engineering reviewer designation is still pending. Migration and deployment must not proceed without the separately requested approval.
