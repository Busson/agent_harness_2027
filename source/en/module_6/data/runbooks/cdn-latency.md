# Runbook: image slowness on the CDN

## Signals
- CDN p95 latency above 800 ms; pages open without images.

## What to do
1. Check whether there was a catalog publication in the previous 30 minutes.
2. Purge the CDN cache. Propagation takes about 20 minutes: notify customer support.
