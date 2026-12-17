"""Synthetic Indian retail snapshot. Prices and costs are INR excluding tax."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D, ROUND_HALF_UP
import random

from app.db.schema_v1 import metadata

IST = timezone(timedelta(hours=5, minutes=30))
START = datetime(2025, 1, 1, tzinfo=IST)
END = START.replace(year=2026)
CUTOFF = END + timedelta(days=21)
VERSION = "1.0"
TABLES = [t for t in metadata.sorted_tables if t.name not in ("datasets", "import_runs")]
PLACES = [
    ("Mumbai", "Maharashtra", "400001"), ("Bengaluru", "Karnataka", "560001"),
    ("New Delhi", "Delhi", "110001"), ("Jaipur", "Rajasthan", "302001"),
    ("Patna", "Bihar", "800001"), ("Guwahati", "Assam", "781001"),
    ("Pune", "Maharashtra", "411001"), ("Kolkata", "West Bengal", "700001"),
    ("Chennai", "Tamil Nadu", "600001"), ("Lucknow", "Uttar Pradesh", "226001"),
]
# product, category, price, unit cost, return probability, popularity
CATALOG = [
    ("Pulse earbuds", "Electronics", 2499, 2120, .06, 22),
    ("Cotton kurta", "Apparel", 999, 410, .24, 12),
    ("Relaxed jeans", "Apparel", 1599, 680, .19, 9),
    ("Travel charger", "Electronics", 1299, 685, .04, 9),
    ("Steel bottle", "Home", 749, 290, .04, 10),
    ("Desk lamp", "Home", 1499, 670, .07, 6),
    ("Laptop sleeve", "Accessories", 899, 295, .06, 8),
    ("Canvas backpack", "Accessories", 1799, 795, .09, 8),
    ("Running tee", "Apparel", 699, 265, .12, 10),
    ("Storage set", "Home", 1199, 490, .05, 6),
]


def rupees(value):
    return D(value).quantize(D(".01"), rounding=ROUND_HALF_UP)


def generate(count=12000, seed=42):
    rng = random.Random(seed)
    rows = {t.name: [] for t in TABLES}

    def add(table, **fields):
        key = list(metadata.tables[table].primary_key.columns)[1].name
        if key not in fields:
            fields[key] = len(rows[table]) + 1
        rows[table].append(fields)
        return fields[key]

    for city, state, postal in PLACES:
        add("locations", city=city, state=state, postal_code=postal)
    for i, (name, category, *_) in enumerate(CATALOG, 1):
        add("products", sku=f"MX-{i:03}", name=name, category=category)

    dates = rng.choices(range(365), weights=[
        1.8 if (START + timedelta(days=d)).month in (10, 11) else 1 for d in range(365)
    ], k=count)
    times = sorted(START + timedelta(days=d, seconds=rng.randrange(7*3600, 24*3600)) for d in dates)
    homes = {}
    for when in times:
        customer = rng.randint(1, max(1, count * 2 // 3))
        if customer not in homes:
            homes[customer] = rng.randint(1, len(PLACES))
            add("customers", customer_id=customer, customer_code=f"SYN-{customer:06}")
        place = homes[customer]
        cod = rng.random() < (.71 if place in (5, 10) else .39)
        cancelled = rng.random() < .045
        failed = not cancelled and rng.random() < (
            (.29 if place in (5, 10) else .095) if cod else .012)
        sold = not (cancelled or failed)
        status = "cancelled" if cancelled else "failed" if failed else "delivered"
        oid = add("orders", ordered_at=when, customer_id=customer, location_id=place,
                  status=status, method="cod" if cod else "prepaid")
        delivery = when + timedelta(days=rng.randint(2, 6))
        received = delivery + timedelta(days=rng.randint(2, 10))
        capture = refund = D(0)
        items = rng.choices(range(len(CATALOG)), weights=[p[-1] for p in CATALOG],
                            k=rng.choices([1, 2, 3], [72, 23, 5])[0])
        for line, pid in enumerate(items, 1):
            _, category, price, cost, probability, _ = CATALOG[pid]
            qty = 2 if rng.random() < .15 else 1
            festive = when.month in (10, 11)
            pct = rng.choice([10, 20, 25, 30] if category == "Apparel" else [0, 0, 5, 10])
            pct = pct + 5 if festive else pct
            discount = rupees(D(price * qty * pct) / 100) if sold else D(0)
            net = price * qty - discount if sold else D(0)
            rate = D(5 if category == "Apparel" else 18)
            tax = rupees(net * rate / 100)
            capture += net + tax
            ref = dict(order_id=oid, line_no=line)
            add("order_items", **ref, product_id=pid+1, quantity=qty, unit_price=D(price),
                unit_cost=D(cost), gst_rate=rate, gst_amount=tax)
            if discount:
                add("discounts", **ref, amount=discount, promotion="Festival" if festive else "Seasonal")
            if sold and rng.random() < probability:
                units = rng.randint(1, qty)
                value = rupees(net * units / qty)
                refund += value + rupees(tax * units / qty)
                rid = add("returns", **ref, quantity=units, received_at=received,
                          recovered=rupees(D(cost * units * rng.choice([60, 95, 100])) / 100),
                          reason="Fit" if category == "Apparel" else "Quality")
                add("refund_lines", **ref, amount=value, return_id=rid,
                    recognised_at=received + timedelta(days=1))
                rows["orders"][-1]["status"] = "returned"
        if cancelled:
            continue
        freight = rng.randint(48, 85) + (65 if place == 6 else 0) + 14 * (len(items)-1)
        if place == 6 and rng.random() < .14:
            freight += 220
        add("shipments", order_id=oid, direction="outbound", carrier="SwiftParcel",
            outcome="failed" if failed else "delivered", event_at=delivery,
            freight=D(freight), fulfilment=D(24))
        if failed or refund:
            add("shipments", order_id=oid, direction="reverse", carrier="SwiftParcel",
                outcome="received", event_at=received, freight=D(freight-10), fulfilment=D(12))
        if sold:
            add("payments", order_id=oid, event="capture", principal=capture,
                fee=D(35) if cod else rupees(capture * D(".019")),
                event_at=delivery if cod else when)
        if refund:
            add("payments", order_id=oid, event="refund", principal=refund, fee=D(0),
                event_at=received + timedelta(days=1))
    return rows
