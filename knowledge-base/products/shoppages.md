# ShopPages: overview

ShopPages is the online shop. It hosts the product pages, basket and checkout, and passes orders to ShipDesk and stock changes to Stockroom. Main areas: Checkout, Catalogue, Themes, Discounts and Search. Changes to products and themes go live within five minutes, once the page cache has refreshed.

---

## Checkout errors

If shoppers cannot pay, first open Checkout, Payment log. Error PAY-302 means the payment provider's keys have expired and must be entered again. Error PAY-500 is a problem on our side and should be reported straight away with the time it began. If only some cards fail, the log shows the bank's reason, and those shoppers should try another card. Offering pay on collection keeps orders coming in while cards are unavailable.

---

## Shoppers are charged but no order appears

This happens when the payment succeeds and the confirmation does not reach ShopPages. The payment is listed under Unmatched payments with the shopper's email. Choose Create order to rebuild the order from the saved basket. Do not ask the shopper to pay again. If more than a few payments are unmatched within an hour, contact support, because the connection to the payment provider may be broken.

---

## Slow product pages

Pages are usually slow because of very large images or many third-party scripts. Keep images under 500 KB and remove scripts that are no longer used. The Speed panel lists the five heaviest items on each page. If the whole shop is slow for everyone, including the admin area, check the status page and report it with your shop address and region.

---

## Discounts and promotions

Discount codes can have a start and end time, a minimum spend and a limit per shopper. Times use the shop's time zone, not the browser's. A code that shows Not valid for this basket usually excludes sale items. Automatic promotions and codes do not combine unless Allow combining is on. A scheduled promotion can be previewed before it starts.

---

## Catalogue updates and missing products

A product is hidden when it is a draft, has no price for the shopper's currency, or is out of stock with Hide when sold out turned on. Prices come from ShopPages, and stock comes from Stockroom. If products disappeared after a bulk edit, open Catalogue history and choose Restore. History is kept for 30 days.

---

## Themes and design

Themes can be edited in a draft copy without changing the live shop. Publishing replaces the live theme, and the last ten published versions can be restored. Custom fonts must be uploaded as WOFF2. If the layout is broken on phones only, check custom blocks with a fixed width.
