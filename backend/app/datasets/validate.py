"""Strict validation for the v1 synthetic snapshot, before any database writes."""
from collections import defaultdict
from datetime import datetime
from decimal import Decimal

import sqlalchemy as sa

from .sample import CUTOFF, END, START, TABLES, rupees


def require(condition, context, message):
    if not condition:
        raise ValueError(f"{context}: {message}")


def validate(rows, *, start=START, cutoff=CUTOFF, order_end=END):
    require(set(rows) == {t.name for t in TABLES}, "snapshot", "unexpected or missing table")
    require(rows["orders"], "orders", "empty")
    groups = defaultdict(lambda: defaultdict(list))
    keys = {}
    for table in TABLES:
        name = table.name
        fields = {c.name: c.type for c in table.c if c.name != "dataset_id"}
        primary = [c.name for c in table.primary_key if c.name != "dataset_id"]
        keys[name] = set()
        unique = {tuple(c.name for c in con.columns if c.name != "dataset_id"): set()
                  for con in table.constraints if isinstance(con, sa.UniqueConstraint)}
        parents = [(fk.referred_table.name, [e.parent.name for e in fk.elements
                    if e.parent.name != "dataset_id"]) for fk in table.foreign_key_constraints
                   if fk.referred_table.name != "datasets"]
        for i, row in enumerate(rows[name], 1):
            ctx = f"{name} row {i}"
            require(row.keys() == fields.keys(), ctx, "missing or unexpected columns")
            for field, dtype in fields.items():
                v = row[field]
                require(type(v) is dtype.python_type, ctx, f"missing or invalid {field}")
                if isinstance(v, Decimal):
                    require(v.is_finite() and 0 <= v < 10**16 and v == rupees(v), ctx, field)
                elif isinstance(v, datetime):
                    require(v.utcoffset() is not None and start <= v <= cutoff, ctx, field)
                elif isinstance(v, int):
                    require(0 < v < 2**31, ctx, field)
                else:
                    require(v.strip() and "\x00" not in v, ctx, field)
            pk = tuple(row[k] for k in primary)
            require(pk not in keys[name], ctx, "duplicate key")
            keys[name].add(pk)
            for cols, seen in unique.items():
                value = tuple(row[c] for c in cols)
                require(value not in seen, ctx, "duplicate relationship")
                seen.add(value)
            for parent, cols in parents:
                if parent == "returns":  # composite checked against the matching line below
                    continue
                require(tuple(row[c] for c in cols) in keys[parent], ctx, f"orphan {parent}")
            if "order_id" in row:
                groups[row["order_id"]][name].append(row)
    for oid, group in groups.items():
        validate_order(oid, group, order_end)
    return groups


def validate_order(oid, group, order_end=END):
    ctx = f"order {oid}"
    order = group["orders"][0]
    date, status, method = order["ordered_at"], order["status"], order["method"]
    require(date < order_end and method in {"prepaid", "cod"}, ctx, "order date or method")
    require(status in {"delivered", "returned", "cancelled", "failed"}, ctx, "status")
    sold = status in {"delivered", "returned"}
    shipments = {s["direction"]: s for s in group["shipments"]}
    directions = {"outbound", "reverse"} if status in {"failed", "returned"} else (
        {"outbound"} if sold else set())
    require(set(shipments) == directions, ctx, "shipment coverage")
    if directions:
        out = shipments["outbound"]
        require(out["event_at"] >= date and out["outcome"] == ("delivered" if sold else "failed"),
                ctx, "outbound chronology or outcome")
    if "reverse" in directions:
        rev = shipments["reverse"]
        require(rev["event_at"] >= out["event_at"] and rev["outcome"] == "received",
                ctx, "reverse chronology or outcome")
    discounts = {r["line_no"]: r["amount"] for r in group["discounts"]}
    returns = {r["line_no"]: r for r in group["returns"]}
    refunds = {r["line_no"]: r for r in group["refund_lines"]}
    require(bool(returns) == (status == "returned") and returns.keys() == refunds.keys(),
            ctx, "return coverage")
    require(group["order_items"] and (sold or not discounts), ctx, "items or discount")
    capture = refund = Decimal(0)
    for row in group["order_items"]:
        line, qty = row["line_no"], row["quantity"]
        net = row["unit_price"] * qty - discounts.get(line, 0) if sold else Decimal(0)
        tax = row["gst_amount"]
        require(net >= 0 and row["gst_rate"] <= 100 and tax == rupees(net * row["gst_rate"] / 100),
                ctx, "discount or GST")
        capture += net + tax
        if line in returns:
            ret, credit = returns[line], refunds[line]
            n = ret["quantity"]
            require(ret["return_id"] == credit["return_id"] and n <= qty
                    and ret["recovered"] <= n * row["unit_cost"], ctx, "return bounds or link")
            require(rev["event_at"] == ret["received_at"] <= credit["recognised_at"],
                    ctx, "return chronology")
            require(credit["amount"] == rupees(net * n / qty), ctx, "refund amount")
            refund += credit["amount"] + rupees(tax * n / qty)
    payments = {p["event"]: p for p in group["payments"]}
    expected = {"capture": capture} if sold else {}
    if returns:
        expected["refund"] = refund
    require(payments.keys() == expected.keys(), ctx, "payment coverage")
    for event, value in expected.items():
        p = payments[event]
        earliest = max(r["recognised_at"] for r in refunds.values()) if event == "refund" else (
            out["event_at"] if method == "cod" else date)
        require(value == p["principal"] and earliest <= p["event_at"], ctx, "payment mismatch")
    if sold:
        require(payments["capture"]["event_at"] <= out["event_at"], ctx, "capture after delivery")
