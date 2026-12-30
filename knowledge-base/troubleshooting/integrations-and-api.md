# Integrations and API: overview

Fernhollow products connect to accounting, marketplace and marketing tools. Ready-made connectors are listed on the Integrations page. The public API and webhooks cover everything else.

---

## Accounting connector stops syncing

The accounting connector sends daily totals each night. If it stops, open Integrations and read the last error. INT-401 means the permission given by the accounting tool has expired, and an admin must reconnect. INT-409 means a tax code or ledger account was renamed or removed and must be matched again. Days that were missed can be sent again with Resend, and days already sent are skipped.

---

## Marketplace orders are missing or duplicated

Marketplace orders are collected every ten minutes. Missing orders usually have a product whose SKU does not exist in Stockroom, and they wait on the Unmatched orders list. Duplicates appear when the same marketplace account is connected twice. Disconnect one connection, then use Merge duplicates. Stock sent to a marketplace can be reduced by a safety amount to avoid overselling.

---

## Webhooks

Webhooks are sent within a few seconds and expect a 2xx answer within ten seconds. Failed deliveries are tried again for 24 hours and then dropped. After 100 failures in a row the webhook is turned off and the admin receives an email. Each message carries a signature header that should be checked against the signing secret. The same event can arrive twice, so store the event ID and ignore repeats.

---

## API limits and errors

The API allows 120 requests per minute on Professional, 300 on Business and 1,000 on Enterprise. Starter has no API access. A 429 answer includes a Retry-After header with the number of seconds to wait. A 403 means the key lacks the scope for that call. Keys are shown only once, when they are created. A lost key must be replaced.

---

## Performance across the suite

If several products are slow at the same time, check the status page first. Planned maintenance is on Sundays between 02:00 and 04:00 UTC and is announced five days ahead. When reporting slowness, include the product, the shop or site, the time it began and how many people are affected.
