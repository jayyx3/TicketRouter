# ShipDesk: overview

ShipDesk turns paid orders into parcels. It compares carrier prices, prints labels, books collections and sends tracking updates. Main areas: Labels, Carriers, Tracking, Returns and Shipping Rules. Orders arrive from ShopPages and TillPoint within two minutes. Each site has its own collection address, label printer and carrier accounts.

---

## Labels do not print or come out blank

Blank labels are nearly always a paper size mismatch. ShipDesk sends 100 x 150 mm labels by default, so set the printer driver to the same size. If nothing prints, check that the ShipDesk Print Helper is running and shows Connected. Error SHP-210 means the helper is older than version 3.2 and must be updated. Labels can always be downloaded as PDF while the printer is being fixed.

---

## Carrier rejects a shipment

Error SHP-422 means the carrier refused the shipment details. The most common reasons are a missing phone number, a postcode that does not match the town, or a parcel heavier than the service allows. The carrier's own message is shown under the error. Error SHP-503 means the carrier's system is unavailable. ShipDesk retries for 30 minutes, and switching to another carrier lets the warehouse keep working.

---

## Tracking is not updating

ShipDesk asks carriers for tracking updates every 30 minutes. New parcels show Label created until the carrier scans them for the first time. If a parcel has no update after 24 hours, compare it with the carrier's own site. If the carrier shows progress and ShipDesk does not, reconnect the carrier account under Carriers. Customers receive an email at Shipped, Out for delivery and Delivered.

---

## Shipping rules

Rules pick a carrier and service from weight, destination, order value or tag. Rules are checked from top to bottom and the first match wins, so put specific rules above general ones. Use Test rule with a real order number to see which rule applies. An order that matches no rule waits in the Needs a decision list.

---

## Returns

Customers can request a return from a link in their delivery email. Approving a return creates a return label and, once the parcel is scanned at the warehouse, adds the units back to Stockroom. If returned units do not reappear in stock, check that the return location is linked to a Stockroom site. Refunds are issued from the original order, not from ShipDesk.

---

## Label charges and voided labels

Unused labels can be voided within 14 days. Carriers take up to 10 working days to credit a voided label, and the credit appears on the next monthly invoice. Duplicate labels for the same order are flagged with an orange mark. If a parcel was charged at a higher weight, the carrier measured it again, and the adjustment lists both weights.
