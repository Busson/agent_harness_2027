# Alert INC-4127

Opened on 2026-12-09 14:09 by the synthetic monitor.

**Symptom:** the checkout error rate rose from 0,3% to 38% starting at 14:05.  
Customers report "Unable to complete payment" when finalizing their purchases.  
Support received 214 complaints in 30 minutes.

Services involved in checkout: `checkout` (frontend), `payments`, `inventory`, `catalog`, `cdn`.
