# Runbook: checkout errors

## Severity
- SEV1: checkout is down for everyone, or there is a data leak.
- SEV2: more than 10% of purchases fail, or an entire payment method has stopped working.
- SEV3: partial degradation, below 10% failures, or slowness only.

## First steps
1. Confirm the symptom in the metrics: error rate and p95 latency of the checkout and the services it depends on.
2. Look for recent changes: deploys and configuration changes in the previous two hours.
3. Search ERROR-level logs for the services with the most errors since the symptom began.
4. If a recent change coincides with the start of the errors, the first remedy is to roll it back.
   Only then investigate the definitive fix.

## Communication
Update the status page every 30 minutes while the incident is open.
