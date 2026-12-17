"""Reconcile SQL against the independent Milestone 1 sample and reference math."""
from datetime import date
from decimal import Decimal
import os

import sqlalchemy as sa

from app.datasets.load import digest
from app.datasets.reconcile import allocate, reference
from app.datasets.sample import generate
from app.datasets.validate import validate
from app.db.schema_v1 import datasets
from .engine import Filters, Snapshot
from .metrics import MONEY


def verify_products(snapshot, groups, allocations):
    """Rebuild product totals from raw item IDs, not SQL statuses on returned baskets."""
    totals = {}
    for oid, group in groups.items():
        delivered = group["orders"][0]["status"] in ("returned", "delivered")
        discounts = {r["line_no"]: r["amount"] for r in group["discounts"]}
        credits = {r["line_no"]: r["amount"] for r in group["refund_lines"]}
        restored = {r["line_no"]: r["recovered"] for r in group["returns"]}
        for item in group["order_items"]:
            line = item["line_no"]
            product = item["product_id"]
            record = totals.setdefault(product, dict(
                orders=set(), delivered=set(), returned=set(), net=Decimal(0), contribution=Decimal(0)))
            record["orders"].add(oid)
            record["contribution"] -= sum(a[line] for a in allocations[oid].values())
            if delivered:
                record["delivered"].add(oid)
                if line in restored:
                    record["returned"].add(oid)
                sales = item["quantity"] * item["unit_price"] - discounts.get(line, 0) - credits.get(line, 0)
                record["net"] += sales
                record["contribution"] += sales - item["quantity"] * item["unit_cost"] + restored.get(line, 0)
    for product, record in totals.items():
        expected = {k: len(v) if isinstance(v, set) else v for k, v in record.items()}
        compare(snapshot.select(Filters(product_id=product)).summary(), expected, product)


def compare(actual, expected, label):
    differences = {k: (actual[k], v) for k, v in expected.items() if actual[k] != v}
    if differences:
        raise ValueError(f"{label}: {differences}")


def reconcile(connection, rows):
    groups = validate(rows)
    uid = connection.execute(sa.select(datasets.c.dataset_id).where(
        datasets.c.digest == digest(rows))).scalar_one()
    snapshot = Snapshot(connection, uid)
    scope = snapshot.select()
    result = scope.summary()
    compare(result, reference(groups), "snapshot")
    orders = connection.execute(sa.text(
        "SELECT * FROM order_facts WHERE dataset_id=:uid"), {"uid": uid}).mappings().all()
    if len(orders) != len(groups):
        raise ValueError("Order count mismatch")
    allocations = {}
    for order in orders:
        oid = order["order_id"]
        group = groups[oid]
        expected = reference({oid: group})
        compare(order, {k: expected[k] for k in MONEY if k != "recovered"}, oid)
        allocations[oid] = {k: allocate(expected[k], group["order_items"])
                            for k in ("freight", "fulfilment", "fees")}
    if len(scope.lines) != len(rows["order_items"]):
        raise ValueError("Line count mismatch")
    for row in scope.lines.itertuples():
        for key, values in allocations[row.order_id].items():
            if getattr(row, key) != values[row.line_no]:
                raise ValueError(f"Allocation mismatch {row.order_id}/{row.line_no} {key}")
    verify_products(snapshot, groups, allocations)
    for key in ("product", "category", "city", "state", "status", "method", "promotion",
                "reason", "buyer_type", "segment", "month", "quarter"):
        parts = scope.trend(key) if key in ("month", "quarter") else scope.breakdown(key)
        compare({k: sum(r[k] for r in parts) for k in MONEY}, {k: result[k] for k in MONEY}, key)
    states = {r["location_id"]: r["state"] for r in rows["locations"]}
    for filters in (Filters(state="Maharashtra"), Filters(status="returned"),
                    Filters(method="cod", status="failed"),
                    Filters(start=date(2025, 10, 1), end=date(2025, 12, 31))):
        subset = {}
        for oid, group in groups.items():
            order = group["orders"][0]
            day = order["ordered_at"].date()
            if ((not filters.start or day >= filters.start) and (not filters.end or day <= filters.end)
                    and (not filters.state or states[order["location_id"]] == filters.state)
                    and (not filters.method or order["method"] == filters.method)
                    and (not filters.status or order["status"] == filters.status)):
                subset[oid] = group
        compare(snapshot.select(filters).summary(), reference(subset), filters)
    return scope


def main():
    with sa.create_engine(os.environ["DATABASE_URL"]).connect() as connection:
        scope = reconcile(connection, generate())
    print("Verified sample", scope.metadata["digest"])
    print(scope.summary())
    for row in scope.performance():
        print(row["product"], row["net"], row["contribution"], row["margin"])
    customers = scope.customers()
    print({k: v for k, v in customers.items() if k != "customers"})
    print("Cohort cells", len(scope.cohorts()))


if __name__ == "__main__":
    main()
