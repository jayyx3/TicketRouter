"""Build data/accounts.json and data/tickets.json.

Run from the project root:  python data/generator/build.py

Accounts, labels, dates and statuses come from fixed random choices, so they
are the same on every run. Gemini only writes the ticket wording. Finished
wording is kept in var/ticket_text.json, so an interrupted run continues.
"""

from __future__ import annotations

import json
import os
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(Path(__file__).parent)]

from scenarios import SCENARIOS  # noqa: E402

TICKETS_PER_SCENARIO = 5
START = datetime(2026, 6, 1, tzinfo=timezone.utc)
AS_OF = datetime(2026, 12, 28, 18, tzinfo=timezone.utc)
CACHE = ROOT / "var" / "ticket_text.json"

PRODUCTS = ["Stockroom", "ShipDesk", "ShopPages", "TillPoint", "SalesLens"]
OPEN = {"Open", "In Progress", "Pending Customer"}

# company, industry, region, plan, health, products by first letters, notes
# (K = Stockroom, D = ShipDesk, P = ShopPages, T = TillPoint, L = SalesLens)
ACCOUNTS = [
    ("Alder & Finch Books", "Books", "UK", "Professional", "Healthy", "KPT", []),
    ("Bramblewick Garden Centres", "Home and Garden", "UK", "Business", "At Risk", "KDPTL", ["Finance director asked for a lower price at renewal", "Operations lead is comparing two other suppliers"]),
    ("Cobalt Cycle Works", "Sports", "EU-West", "Professional", "Healthy", "KDP", []),
    ("Dunmarrow Outdoor", "Sports", "US-East", "Enterprise", "Healthy", "KDPTL", []),
    ("Elmhollow Pharmacy Group", "Health", "UK", "Enterprise", "At Risk", "KDTL", ["Chief operating officer asked for a written recovery plan"]),
    ("Fennimore Shoes", "Fashion", "EU-West", "Business", "Healthy", "KDPT", []),
    ("Goldcrest Bakeries", "Food", "UK", "Business", "Healthy", "KTL", []),
    ("Harrowgate Toys", "Toys", "US-East", "Professional", "At Risk", "KDPT", ["Main contact left the company in November"]),
    ("Inkberry Stationers", "Stationery", "EU-West", "Starter", "Healthy", "PT", []),
    ("Juniper Lane Homeware", "Home and Garden", "US-West", "Business", "Healthy", "KDPL", []),
    ("Kestrel Audio", "Electronics", "US-East", "Professional", "Churning", "KDP", ["Gave notice that the contract will not be renewed", "Asked how to export all data"]),
    ("Larkspur Florists", "Flowers", "UK", "Starter", "Healthy", "PT", []),
    ("Mossbank Farm Shops", "Food", "UK", "Professional", "Healthy", "KTL", []),
    ("Northwillow Furniture", "Home and Garden", "EU-North", "Enterprise", "Healthy", "KDPTL", []),
    ("Oakhurst Pet Supplies", "Pets", "US-West", "Business", "At Risk", "KDPL", ["Asked to be released from the annual contract early"]),
    ("Pebblecove Surf", "Sports", "APAC", "Professional", "Healthy", "KDPT", []),
    ("Quillfeather Gifts", "Gifts", "UK", "Starter", "Churning", "PT", ["Told support they are closing their shop in spring"]),
    ("Rookery Lane Clothing", "Fashion", "UK", "Business", "Healthy", "KDPTL", []),
    ("Saltmarsh Fishmongers", "Food", "UK", "Starter", "Healthy", "KT", []),
    ("Thistledown Baby", "Baby", "EU-West", "Business", "Healthy", "KDPL", []),
    ("Umberfield Hardware", "Home and Garden", "US-East", "Enterprise", "At Risk", "KDPTL", ["Usage review was cancelled twice by the customer", "Purchasing team asked for a competing quote"]),
    ("Velmora Cosmetics", "Beauty", "EU-West", "Enterprise", "Healthy", "KDPTL", []),
    ("Wrenfield Grocers", "Food", "UK", "Business", "Healthy", "KDTL", []),
    ("Yarrow & Pike Tools", "Home and Garden", "US-East", "Professional", "Healthy", "KDP", []),
    ("Zephyrine Lighting", "Electronics", "EU-North", "Professional", "Healthy", "KDPL", []),
    ("Ashgrove Wine Merchants", "Drinks", "EU-West", "Business", "Healthy", "KDPT", []),
    ("Birchline Optics", "Health", "EU-North", "Professional", "Healthy", "KTL", []),
    ("Copperleaf Jewellers", "Jewellery", "APAC", "Business", "Churning", "KPTL", ["New owner uses a different system in all other shops"]),
    ("Driftwater Camping", "Sports", "APAC", "Business", "Healthy", "KDPTL", []),
    ("Everglen Nurseries", "Home and Garden", "US-West", "Professional", "Healthy", "KDT", []),
    ("Foxglove Fabrics", "Crafts", "US-West", "Starter", "Healthy", "KP", []),
    ("Greywether Coffee", "Food", "US-West", "Business", "Healthy", "KDPTL", []),
    ("Hazelmoor Antiques", "Gifts", "UK", "Starter", "New", "KPT", []),
    ("Ironbark Workwear", "Fashion", "APAC", "Business", "New", "KDPTL", []),
    ("Jasperton Music", "Music", "US-East", "Professional", "New", "KDPT", []),
    ("Kingsferry Kitchens", "Home and Garden", "EU-West", "Enterprise", "New", "KDPTL", []),
    ("Lindenbrook Teas", "Drinks", "EU-West", "Professional", "New", "KDPT", []),
    # One closed P3 ticket from the summer, while the account record lists two
    # P1 incidents. Records disagree in real life, and one evaluation needs it.
    ("Millrace Sporting Goods", "Sports", "US-East", "Business", "At Risk", "KDPTL", ["Two P1 incidents in December were reported by phone and not logged as tickets"]),
    ("Nettlecombe Crafts", "Crafts", "UK", "Professional", "Healthy", "KDP", []),
    ("Orchard Row Deli", "Food", "US-West", "Professional", "Healthy", "KDTL", []),
]
MISMATCH = "Millrace Sporting Goods"

FIRST = "Amara Bram Celia Dario Edda Farid Greta Hugo Ines Jonas Kaya Lorcan Mina Nils Odette Pavel Rosa Stellan Tomas Una Viktor Wanda Yusuf Zara".split()
LAST = "Abbott Brandt Castellan Dray Ellwood Faber Gifford Holt Iversen Jarrow Keating Lund Marsh Novak Oakes Pryce Quill Renner Sorrell Tamm Usher Vance Whitlock Yates".split()
TITLES = ["Operations Manager", "Head of Retail", "IT Manager", "Owner", "E-commerce Lead", "Finance Director", "Warehouse Manager"]
TAMS = ["Nadia Thorne", "Owen Castell", "Priyanka Rao", "Mateo Silva", "Freya Lindqvist"]
AGENTS = ["Callum Reyes", "Dina Hartmann", "Ewa Kowal", "Felix Moreau", "Hana Ito", "Isaac Bello", "Jutta Weiss", "Kofi Mensah"]
CONNECTORS = ["Accounting", "Marketplace", "Email marketing", "Webhooks", "Loyalty", "Payroll"]

SEATS = {"Starter": (3, 9), "Professional": (12, 60), "Business": (70, 260), "Enterprise": (300, 1200)}
SEAT_PRICE = {"Starter": 300, "Professional": 420, "Business": 480, "Enterprise": 540}
ACTIVE = {"Healthy": (0.78, 0.97), "New": (0.35, 0.7), "At Risk": (0.45, 0.68), "Churning": (0.12, 0.4)}
TRENDS = {"Healthy": ["Stable", "Increasing", "Increasing"], "New": ["Increasing"], "At Risk": ["Declining", "Declining", "Stable"], "Churning": ["Declining", "Inactive"]}
NPS = {"Healthy": (30, 80), "New": (10, 50), "At Risk": (-40, 5), "Churning": (-80, -20)}
WEIGHT = {"Healthy": 1.0, "New": 0.8, "At Risk": 2.6, "Churning": 1.6}


def day(value: datetime) -> str:
    return value.date().isoformat()


def build_accounts(rng: random.Random) -> list[dict]:
    letters = dict(zip("KDPTL", PRODUCTS))
    accounts = []
    for number, (company, industry, region, plan, health, codes, notes) in enumerate(ACCOUNTS, start=2001):
        seats = rng.randint(*SEATS[plan])
        since = (
            datetime(2026, 9, 20, tzinfo=timezone.utc) + timedelta(days=rng.randint(0, 45))
            if health == "New"
            else datetime(2022, 1, 10, tzinfo=timezone.utc) + timedelta(days=rng.randint(0, 1500))
        )
        renewal = since
        while renewal <= AS_OF:
            renewal = renewal + timedelta(days=365)
        review = AS_OF - timedelta(days=rng.randint(20, 75) if health in ("Healthy", "New") else rng.randint(110, 240))
        accounts.append(
            {
                "account_id": f"ACC-{number}",
                "company": company,
                "tam": rng.choice(TAMS),
                "plan_tier": plan,
                "arr_usd": int(round(seats * SEAT_PRICE[plan] * rng.uniform(0.85, 1.1), -2)),
                "seats_licensed": seats,
                "seats_active": max(1, round(seats * rng.uniform(*ACTIVE[health]))),
                "products": [letters[c] for c in codes],
                "health_status": health,
                "usage_trend": rng.choice(TRENDS[health]),
                "open_tickets": 0,
                "p1_tickets_last_30d": 0,
                "customer_since": day(since),
                "renewal_date": day(renewal),
                "last_qbr_date": day(since + timedelta(days=30) if health == "New" else review),
                "primary_contact": {"name": f"{rng.choice(FIRST)} {rng.choice(LAST)}", "title": rng.choice(TITLES)},
                "escalation_notes": notes,
                "nps_score": None if rng.random() < 0.15 else rng.randint(*NPS[health]),
                "last_login_days_ago": rng.randint(12, 40) if health == "Churning" else rng.randint(0, 6),
                "integrations_active": [] if plan == "Starter" else sorted(rng.sample(CONNECTORS, rng.randint(1, 4))),
                "region": region,
                "industry": industry,
            }
        )
    return accounts


def choose_account(rng, accounts, product, area, team, urgency, used) -> dict:
    def fits(a):
        if a["company"] == MISMATCH or a["account_id"] in used or product not in a["products"]:
            return False
        if (team == "Customer Onboarding") != (a["health_status"] == "New") and (team == "Customer Onboarding" or rng.random() < 0.6):
            return False
        return not (area == "API" and a["plan_tier"] == "Starter")

    options = [a for a in accounts if fits(a)]
    if not options:  # more tickets than new customers for this product
        options = [a for a in accounts if a["health_status"] == "New" and product in a["products"]]
    weights = [WEIGHT[a["health_status"]] ** (2 if urgency in ("P1", "P2") else 1) for a in options]
    return rng.choices(options, weights)[0]


def build_tickets(rng: random.Random, accounts: list[dict]) -> list[dict]:
    """Everything about each ticket except its wording."""
    drafts = []
    for index, (product, area, category, team, facts, impacts) in enumerate(SCENARIOS):
        used: set[str] = set()
        for n in range(TICKETS_PER_SCENARIO):
            urgency, impact = impacts[n % len(impacts)]
            account = choose_account(rng, accounts, product, area, team, urgency, used)
            used.add(account["account_id"])
            since = datetime.fromisoformat(account["customer_since"]).replace(tzinfo=timezone.utc)
            first = max(START, since + timedelta(days=1))
            last = min(AS_OF, first + timedelta(days=50)) if team == "Customer Onboarding" else AS_OF
            created = first + timedelta(seconds=rng.randint(0, int((last - first).total_seconds())))
            created = created.replace(hour=rng.randint(6, 17), microsecond=0)
            drafts.append({"scenario": index, "n": n, "account": account, "product": product, "product_area": area, "category": category,
                           "team": team, "facts": facts, "urgency": urgency, "impact": impact, "created": created})

    # The mismatch account gets exactly one ticket: an old, minor one.
    millrace = next(a for a in accounts if a["company"] == MISMATCH)
    chosen = next(d for d in drafts if d["product_area"] == "Tracking" and d["urgency"] == "P3" and d["category"] == "Bug")
    chosen.update(account=millrace, created=datetime(2026, 8, 5, 10, 24, tzinfo=timezone.utc))

    drafts.sort(key=lambda d: d["created"])
    for number, d in enumerate(drafts, start=30001):
        age = (AS_OF - d["created"]).days
        if d["account"] is millrace:
            status = "Closed"
        elif age > 45:
            status = rng.choices(["Closed", "Resolved", "Open"], [70, 27, 3])[0]
        elif age > 10:
            status = rng.choices(["Closed", "Resolved", "In Progress", "Pending Customer", "Open"], [20, 40, 18, 14, 8])[0]
        else:
            status = rng.choices(["Resolved", "In Progress", "Pending Customer", "Open"], [15, 35, 15, 35])[0]
        hours = {"P1": 9, "P2": 40, "P3": 110, "P4": 190}[d["urgency"]] * rng.uniform(0.3, 1.6)
        unhappy = d["account"]["health_status"] in ("At Risk", "Churning")
        done = status not in OPEN
        d.update(
            ticket_id=f"TKT-{number}",
            status=status,
            updated=min(AS_OF, d["created"] + timedelta(hours=hours)).replace(microsecond=0),
            agent=rng.choice(AGENTS),
            channel=rng.choices(["email", "portal", "chat", "phone"], [35, 35, 18, 12])[0],
            score=rng.choices([1, 2, 3, 4, 5], [15, 25, 30, 20, 10] if unhappy else [3, 6, 16, 37, 38])[0] if done and rng.random() < 0.65 else None,
        )
    return drafts


def add_counts(accounts: list[dict], drafts: list[dict]) -> None:
    for account in accounts:
        mine = [d for d in drafts if d["account"] is account]
        account["open_tickets"] = sum(d["status"] in OPEN for d in mine)
        account["p1_tickets_last_30d"] = sum(d["urgency"] == "P1" and d["created"] > AS_OF - timedelta(days=30) for d in mine)
        if account["company"] == MISMATCH:
            account["p1_tickets_last_30d"] = 2


# --------------------------------------------------------------------- wording

STYLES = [
    "short and direct, two or three sentences",
    "friendly and detailed, five to seven sentences",
    "a little annoyed but polite, four sentences",
    "matter-of-fact, with the steps they already tried",
    "written in a hurry, plain words, three or four sentences",
]

PROMPT = """Write {count} support tickets that customers of Fernhollow, a software suite for shops and warehouses, might send.

Product: {product} ({area})
Situation: {facts}

{details}

Rules:
- Each ticket has a subject (4 to 10 words) and a body in the customer's own voice.
- The subjects must all be different from each other and describe the problem, not the company.
- Name {product} in the subject or the body.
- Express each ticket's impact clearly, in the customer's words. Do not make it bigger or smaller than described.
- Add realistic details such as place, time, item or number of people, different in every ticket. They must agree with the impact.
- Never write priority codes or words such as P1, P2, severity or category names.
- No email addresses, phone numbers, web links or placeholders in brackets. Sign with the given first name only if the style is friendly.
- Do not explain the cause unless the situation gives it."""

SCHEMA = {
    "title": "Tickets",
    "type": "object",
    "properties": {
        "tickets": {
            "type": "array",
            "items": {"type": "object", "properties": {"subject": {"type": "string"}, "body": {"type": "string"}}, "required": ["subject", "body"]},
        }
    },
    "required": ["tickets"],
}
BANNED = re.compile(r"\bP[1-4]\b|severity|https?://|\S+@\S+|\[[^\]]+\]", re.IGNORECASE)


def problems(texts: list[dict], product: str, expected: int) -> str | None:
    if len(texts) != expected:
        return "wrong number of tickets"
    if len({t["subject"].strip().lower() for t in texts}) != expected:
        return "repeated subject"
    for t in texts:
        text = f"{t['subject']}\n{t['body']}"
        if BANNED.search(text):
            return f"banned text: {BANNED.search(text).group()}"
        if product.lower() not in text.lower():
            return "product not named"
    return None


def write_texts(drafts: list[dict]) -> dict[str, list[dict]]:
    from dotenv import load_dotenv
    from langchain_google_genai import ChatGoogleGenerativeAI

    load_dotenv(ROOT / ".env")
    model = ChatGoogleGenerativeAI(model=os.getenv("GEMINI_LLM_MODEL") or "gemini-3.5-flash-lite", temperature=1.0, max_retries=1)
    writer = model.with_structured_output(SCHEMA)
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    lock, slot = threading.Lock(), [0.0]

    def wait_for_slot():  # the free tier allows 15 requests a minute
        with lock:
            start = max(time.monotonic(), slot[0])
            slot[0] = start + 4.6
        time.sleep(max(0.0, start - time.monotonic()))

    def write(index: int) -> None:
        group = sorted((d for d in drafts if d["scenario"] == index), key=lambda d: d["n"])
        details = "\n".join(
            f"Ticket {i}: from {d['account']['primary_contact']['name'].split()[0]}, {d['account']['company']} "
            f"({d['account']['industry']}, {d['account']['seats_licensed']} users). Impact: {d['impact']} Style: {STYLES[(index + i) % 5]}."
            for i, d in enumerate(group, start=1)
        )
        first = group[0]
        prompt = PROMPT.format(count=len(group), product=first["product"], area=first["product_area"], facts=first["facts"], details=details)
        for attempt in range(8):
            wait_for_slot()
            try:
                texts = writer.invoke(prompt)["tickets"]
            except Exception as error:  # rate limit or overload: wait and repeat
                print(f"  {index}: {str(error)[:120]}", flush=True)
                time.sleep(15)
                continue
            issue = problems(texts, first["product"], len(group))
            if issue is None:
                with lock:
                    cache[str(index)] = texts
                    CACHE.parent.mkdir(exist_ok=True)
                    CACHE.write_text(json.dumps(cache, indent=1, ensure_ascii=False), encoding="utf-8")
                    print(f"{len(cache)}/{len(SCENARIOS)}", flush=True)
                return
            print(f"  {index}: {issue}", flush=True)
        raise RuntimeError(f"Could not write scenario {index}; run the script again.")

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(write, [i for i in range(len(SCENARIOS)) if str(i) not in cache]))
    return cache


def stamp(value: datetime) -> str:
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> None:
    rng = random.Random(2026)
    accounts = build_accounts(rng)
    drafts = build_tickets(rng, accounts)
    add_counts(accounts, drafts)
    if "--dry-run" in sys.argv:
        for a in accounts:
            mine = [d for d in drafts if d["account"] is a]
            print(a["account_id"], a["company"][:26].ljust(26), a["health_status"].ljust(8), a["usage_trend"].ljust(10), f"open {a['open_tickets']} p1/30d {a['p1_tickets_last_30d']} total {len(mine)}",
                  " ".join(f"{day(d['created'])[5:]}:{d['urgency']}" for d in mine if d["urgency"] in ("P1", "P2")))
        return

    texts = write_texts(drafts)
    tickets = []
    for d in drafts:
        text, account = texts[str(d["scenario"])][d["n"]], d["account"]
        tickets.append(
            {
                "ticket_id": d["ticket_id"],
                "account_id": account["account_id"],
                "company": account["company"],
                "subject": text["subject"].strip(),
                "body": text["body"].strip(),
                "product": d["product"],
                "product_area": d["product_area"],
                "category": d["category"],
                "urgency": d["urgency"],
                "team": d["team"],
                "status": d["status"],
                "plan_tier": account["plan_tier"],
                "assigned_agent": d["agent"],
                "created_at": stamp(d["created"]),
                "updated_at": stamp(d["updated"]),
                "tags": [d["product"].lower(), d["product_area"].lower().replace(" ", "-")],
                "channel": d["channel"],
                "satisfaction_score": d["score"],
            }
        )
    for name, rows in (("accounts", accounts), ("tickets", tickets)):
        (ROOT / "data" / f"{name}.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(accounts)} accounts and {len(tickets)} tickets.")


if __name__ == "__main__":
    main()
