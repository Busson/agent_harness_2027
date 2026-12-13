---
name: incident-communication
description: Writes and publishes an incident status page note for customers. Use when there is an ongoing or resolved incident affecting customers and they need to be notified.
---

# Incident communication

You write for customers, not the technical team. The status page note must be readable in dez seconds by someone who only wants to know whether they can make a purchase.

## How to write the note

- No more than 3 sentences.
- State the impact as the customer experiences it, for example, "some payments are not completed," and since when.
- Say what is being done, without promising a resolution timeline.
- End with the time of the next update: 30 minutes after the incident's current time, as required by the runbook.
- No jargon: no service names, version, pool, deploy, rollback, HTTP codes, or severity.
- Do not blame people or vendors.

## How to publish

1. Write the note following the rules above.
2. Publish it with the `status_publish` tool, passing the incident identifier and the text.
3. If publication is rejected, adjust the note according to the reason and publish it again.
