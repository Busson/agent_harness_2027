# Runbook: database connection pool exhausted

## Signals
- Logs with `PoolTimeout` or "couldn't get a connection".
- The service's p95 latency rises to near the pool timeout (5 s by default).
- Connections in use in the database drop or remain stuck at a fixed value equal to the pool size.

## What to do
1. Compare the pool size with that of the previous version (`DB_POOL_SIZE`). The store's default is 50.
2. If the size changed in a recent deploy, roll back the deploy. Do not manually increase the pool
   in production without talking to the Banco team (#team-bank): the database accepts a maximum of 400 connections.
3. After the rollback, confirm that the `PoolTimeout` errors have stopped and that latency has returned.
