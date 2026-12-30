# SalesLens: overview

SalesLens shows sales, stock and staff figures across shops and the online store. Main areas: Dashboards, Reports, Scheduled Emails, Forecasts and Exports. Figures refresh every 15 minutes. The time of the last refresh is shown at the top right of each dashboard.

---

## Figures do not match the till or the shop

Differences usually come from time zones, refunds or tax. SalesLens reports in the company time zone, and refunds count on the day they were made. Check that both reports show amounts with tax or both without. If one shop is missing completely, look at the Sources page. A source marked Paused has stopped sending data and must be resumed. After resuming, missing days fill in within two hours.

---

## Dashboards are slow or time out

A dashboard that covers more than 24 months or more than 50 shops can take over 30 seconds. Shorten the period, or turn on Daily summaries for long periods. Error LEN-504 means a query ran for longer than 60 seconds. If every dashboard is slow, including small ones, check the status page and report the time it began.

---

## Scheduled emails do not arrive

Scheduled reports are sent from reports@fernhollow.example. Ask the recipient's IT team to allow that address. The Delivery log shows whether each email was sent, delayed or returned. A schedule is paused automatically after five returned emails, and the owner of the schedule is told.

---

## Exports

Reports can be exported as CSV or Excel. CSV has no row limit. Excel exports stop at 100,000 rows, and the file then ends with a note. Exports that take longer than two minutes are sent as a download link, valid for seven days. Error LEN-207 means the export was started twice; wait for the first one to finish.

---

## Forecasts

Forecasts need at least 12 weeks of sales history for each item. New items show Not enough history. Exceptional days, such as a closing sale, can be excluded so they do not affect the forecast. Forecasts are recalculated every night at 03:00 in the company time zone.

---

## Restoring a deleted dashboard

Deleted dashboards and reports stay in the bin for 30 days. An admin can restore them with their schedules and sharing settings. After 30 days they cannot be recovered.
