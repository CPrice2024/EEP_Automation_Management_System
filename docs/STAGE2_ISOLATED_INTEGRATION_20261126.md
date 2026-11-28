# Stage 2 isolated integration verification

The Stage 2 staging hold was tested with a temporary copy of the actual backend source, an empty synthetic operational database and a separate synthetic authentication database. No `.env`, project database, backup or ArcGIS data was copied. ArcGIS HTTP POST requests were blocked in the test process.

The test signs in through the isolated local-account router, enumerates the actual application's OpenAPI path/method pairs, and confirms that every enumerated operational operation and the standard documentation routes are held. It checks that the temporary operational database's hash is unchanged by those blocked requests. Application import and lifespan initialization occur against the temporary database before this hash check; the test does not establish that startup is read-only. The full backend unit suite passed 58 tests.

The staging hold is not mounted in the operational app. Existing import-time schema initialization, startup schema changes and the ArcGIS poller remain outside an HTTP hold. Before operational integration, remove or explicitly control those side effects, finish scoped authorization and audit coverage, review HTTPS/proxy behavior, prepare and rehearse a versioned migration on copies, verify backups, and obtain required approvals. Do not interpret this result as production security or independent review.
