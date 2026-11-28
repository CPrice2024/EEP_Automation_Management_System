# Prototype redemption limits

The isolated HTTP prototype now reserves invitation and reset redemption attempts in its shared SQLite test store before processing tokens. It limits each action to 30 attempts per minute globally and each token to five attempts per minute. Tokens are stored only as SHA-256 digests. Database errors deny redemption with HTTP 503; exceeded limits return 429.

Unit tests exercised concurrent calls, per-token and global limits, expiry of the time window, and store failure. HTTP tests exercised denial after repeated requests and a missing limiter table. All tests used isolated temporary databases.

These limits are a prototype, not a production abuse-control design. The global limit can deny service to legitimate users under attack. The design does not identify trusted clients, provide edge-level protections, operate over a multi-host production store, protect all endpoints, or include load and recovery testing. Login hashing still occurs while holding an SQLite write transaction. Review and resolve these limitations before integration.

The limiter's table is created only by the prototype test initializer. No operational migration has been run, and the authentication prototype remains disconnected from the application.
