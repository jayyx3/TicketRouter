# Data

Everything here is made up. Fernhollow, its five products, the customers and the people do not exist.

Fernhollow sells software to shops and warehouses:

| Product | What it does |
| --- | --- |
| Stockroom | Stock levels, transfers, purchase orders, stocktakes |
| ShipDesk | Shipping labels, carriers, tracking, returns |
| ShopPages | Online shop: catalogue, checkout, discounts |
| TillPoint | Till app for card and cash sales |
| SalesLens | Dashboards, reports, forecasts |

## Files

| File | Contents |
| --- | --- |
| `tickets.json` | 330 support tickets from June to December 2026 |
| `accounts.json` | 40 customer accounts |
| `labels.json` | Labels for 100 tickets, used to measure accuracy |
| `generator/` | The script and scenarios that made the tickets and accounts |
| `../knowledge-base/` | Nine help articles in 59 sections, written for this project |

## How it was made

1. `generator/scenarios.py` describes 66 support situations. Each has a product, area, category, team and one or two levels of impact with a fixed urgency.
2. `generator/build.py` turns each situation into five tickets from different customers, with dates, statuses and scores. These choices use a fixed random seed.
3. Gemini writes the subject and message from that description. The script rejects text that gives away the urgency code, leaves out the product or repeats a subject.

The category, urgency and team are chosen before the text is written, so they fit the ticket. Gemini may still word something more strongly or weakly than intended, so accuracy is measured against a second set of labels in `labels.json`.

Claude, an AI model from Anthropic, read 100 tickets and assigned those labels. They carry the field `labelled_by`. Claude also wrote the situations in step 1, so the two sets are not independent. On the **Label tickets** page, a person can label the same tickets without seeing the AI labels. Each saved label replaces the AI one.

To build the data again, run `python data/generator/build.py`, then `python -m triage_agent.setup_db`. The wording is kept in `var/ticket_text.json`; delete that file to get new wording.

## Ticket fields

| Field | Values |
| --- | --- |
| `ticket_id`, `account_id`, `company` | `account_id` matches a record in `accounts.json` |
| `subject`, `body` | The customer's message |
| `product`, `product_area` | For example `ShipDesk`, `Labels` |
| `category` | Bug, Feature Request, How-To, Performance, Billing, Integration, Onboarding, Data Loss |
| `urgency` | P1 business stopped, P2 major impact, P3 moderate with a workaround, P4 minor |
| `team` | The team that should handle it |
| `status` | Open, In Progress, Pending Customer, Resolved, Closed |
| `plan_tier` | Starter, Professional, Business, Enterprise |
| `assigned_agent`, `tags` | Text and a list of text |
| `created_at`, `updated_at` | UTC time, ISO 8601 |
| `channel` | email, portal, chat, phone |
| `satisfaction_score` | 1 to 5, or null |

## Account fields

| Field | Values |
| --- | --- |
| `account_id`, `company`, `region`, `industry` | Who the customer is |
| `tam`, `primary_contact` | Account manager, and the customer's contact (`name`, `title`) |
| `plan_tier`, `arr_usd`, `products`, `integrations_active` | What they buy and use |
| `seats_licensed`, `seats_active` | Seats bought, and seats used in the last 30 days |
| `health_status` | Healthy, At Risk, Churning, New |
| `usage_trend` | Increasing, Stable, Declining, Inactive |
| `open_tickets`, `p1_tickets_last_30d` | Counted from `tickets.json` as of 28 December 2026 |
| `customer_since`, `renewal_date`, `last_qbr_date` | Dates |
| `escalation_notes` | Notes from the account manager |
| `nps_score` | -100 to 100, or null |
| `last_login_days_ago` | Days since anyone signed in |

One account disagrees with its tickets on purpose. ACC-2038 lists two recent P1 incidents, but its only ticket is an old P3. An evaluation case checks that a brief does not mix the two up.
