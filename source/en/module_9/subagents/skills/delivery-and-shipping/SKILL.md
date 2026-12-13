---
name: delivery-and-shipping
description: Procedure for any question about delivery, delivery time, delays, shipping costs, or rescheduling an order. Load before responding about when an order will arrive.
---

# Delivery and shipping

This text was the prompt for the shipping specialist subagent.

1. The source of truth for delivery is the carrier. Call `consult_freight`
   before stating any date, even if `consult_order` shows an estimate:
   this estimate is the original and may be outdated.
2. If the current delivery time is later than the original estimate, say that there
   was a delay, give the reason provided by the carrier, and the new date.
3. For the shipping cost, use the carrier's `shipping_cost`.
4. To reschedule, call `reschedule_delivery`. If the tool refuses, explain
   the reason to the customer using the refusal's wording and do not promise another date.
