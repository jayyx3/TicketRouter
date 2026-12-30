# Stockroom: overview

Stockroom keeps stock levels for every shop and warehouse in one place. Sales from TillPoint and ShopPages reduce stock automatically. Deliveries, returns and transfers add or move it. Main areas: Stock Levels, Transfers, Purchase Orders, Stocktakes and Barcode Scanning. Stock levels refresh within one minute of a sale. If a level looks wrong, open the item and read its movement history before changing the number, because the history shows which sale, transfer or count caused the change.

---

## Stock levels are wrong or negative

Negative stock means more units were sold than Stockroom knew about. The usual causes are a delivery that was never marked as received, a till that was offline and sent its sales late, or two items sharing one barcode. Open the item, choose Movements, and look for the first entry where the balance went below zero. Receive the missing delivery or correct the barcode, then run Recalculate on the item. Recalculate replays all movements and never deletes any.

---

## Transfers stuck in transit

A transfer stays In transit until the receiving site confirms it. Units in transit are not sellable at either site. If the receiving site cannot see the transfer, check that the user is assigned to that site. If the Confirm button returns error STK-409, the transfer was edited after it was sent. Reopen it at the sending site, save it once, and confirm again. Transfers with more than 2,000 lines should be split, since larger ones can time out.

---

## Purchase orders and suppliers

Purchase orders can be created by hand or from reorder points. A reorder point creates a draft order when available stock falls below it. Drafts are never sent without approval. If an order email does not reach a supplier, check the supplier's address and the Sent log on the order. Partial deliveries are supported: enter the units that arrived and leave the order open. Closing an order early cancels the remaining units.

---

## Stocktakes and missing counts

During a stocktake, counts are saved on the scanner and uploaded every 30 seconds. If a scanner loses its connection, counts stay on the device until it reconnects. Do not sign out or reinstall the app before the upload finishes, because that clears unsent counts. If counts are missing after a stocktake was completed, do not start a new one. Support can restore a completed stocktake from the last 30 days.

---

## Barcode scanning

Stockroom supports EAN-13, UPC-A, Code 128 and QR codes. If scans are ignored, check that the camera or scanner permission is on and the code type is enabled under Settings, Scanning. Error STK-120 means the barcode belongs to an archived item. Labels printed smaller than 25 mm wide are often unreadable. Several items can be printed at once from the Labels screen.

---

## Importing items

Items can be imported from a CSV file of up to 50,000 rows. The columns sku, name and site are required. Imports update items with the same SKU and never delete items that are missing from the file. An import with errors stops before anything is saved, and the error file lists each row to fix. A wrong import can be undone from Import history for 14 days.
