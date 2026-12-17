from datetime import timedelta
from decimal import Decimal as D

import pytest

from app.datasets.load import digest
from app.datasets.sample import START, generate
from app.datasets.validate import validate


def test_full_snapshot():
    rows = generate()
    validate(rows)
    assert len(rows["orders"]) == 12000
    assert {r["ordered_at"].month for r in rows["orders"]} == set(range(1, 13))
    assert {r["status"] for r in rows["orders"]} == {"cancelled", "delivered", "failed", "returned"}
    assert any(r["line_no"] > 1 for r in rows["order_items"])
    assert any(r["freight"] > 300 for r in rows["shipments"])
    assert digest(rows) == digest(generate()) == "dfe8528372be36359da67d11d502426519f28a8383580e698e1c256abee2b014"


@pytest.mark.parametrize("table,field,value", [
    ("orders", "ordered_at", START - timedelta(days=1)),
    ("orders", "ordered_at", "2025-02-30"),
    ("orders", "status", "unknown"),
    ("orders", "customer_id", 999999),
    ("order_items", "product_id", 999999),
    ("order_items", "unit_cost", None),
    ("order_items", "unit_price", D("NaN")),
    ("order_items", "quantity", 0),
    ("order_items", "gst_amount", D(999999)),
    ("discounts", "amount", D(999999)),
    ("payments", "principal", D(999999)),
    ("payments", "fee", D("1.001")),
    ("shipments", "event_at", START),
    ("shipments", "freight", D(-1)),
    ("returns", "quantity", 3),
    ("returns", "recovered", D(999999)),
    ("refund_lines", "return_id", 999999),
    ("refund_lines", "amount", D(999999)),
])
def test_reject_invalid(table, field, value):
    rows = generate(100)
    rows[table][0][field] = value
    with pytest.raises(ValueError):
        validate(rows)


@pytest.mark.parametrize("table", ["shipments", "payments", "refund_lines", "returns"])
def test_missing_event(table):
    rows = generate(100)
    rows[table].pop()
    with pytest.raises(ValueError):
        validate(rows)


def test_duplicate_and_missing_column():
    rows = generate(10)
    rows["orders"].append(rows["orders"][0])
    with pytest.raises(ValueError, match="duplicate"):
        validate(rows)
    rows["orders"].pop()
    del rows["order_items"][0]["unit_cost"]
    with pytest.raises(ValueError, match="missing"):
        validate(rows)
