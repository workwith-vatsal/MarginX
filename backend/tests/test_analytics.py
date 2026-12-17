"""PostgreSQL integration tests. Never migrate the development database here."""
from datetime import date
from decimal import Decimal as D
import pytest
import sqlalchemy as sa

from app.analytics.engine import Filters, Snapshot


def test_milestone_one(sample):
    totals = sample.select().summary()
    assert totals["orders"] == 12000
    assert totals["net"] == D("19874152.00")
    assert totals["gross_profit"] == D("6805013.75")
    assert totals["contribution"] == D("4982802.66")
    assert totals["returned"] == 1348 and totals["units_returned"] == 1479
    assert totals["return_rate"] == D(134800) / 10590
    assert totals["failed_cod"] == 822 and totals["cod_attempts"] == 5135
    assert totals["failed_cod_cost"] == D("149408.00")


def test_product_grain(sample):
    scope = sample.select()
    products = scope.performance()
    assert products[0]["product"] == "Canvas backpack"
    assert products[-1]["product"] == "Running tee"
    earbuds = next(row for row in products if row["product_id"] == 1)
    assert earbuds["high_sales_low_margin"]
    assert earbuds["contribution"] == D("322794.52")
    filtered = sample.select(Filters(product_id=1))
    assert filtered.summary()["net"] == earbuds["net"]
    assert filtered.summary()["contribution"] == earbuds["contribution"]
    # A returned basket can contain both returned and retained products.
    assert filtered.summary()["returned"] < filtered.summary()["delivered"]
    assert sum(r["orders"] for r in products) > scope.summary()["orders"]
    assert sum(r["net"] for r in scope.performance("state")) == scope.summary()["net"]


def test_date_and_region(sample):
    october = sample.select(Filters(start=date(2025, 10, 1), end=date(2025, 10, 31)))
    assert october.summary()["net"] == sample.select().trend()[9]["net"]
    subset = sample.select(Filters(city="Mumbai", state="Maharashtra", method="cod",
                                   status="failed", category="Apparel"))
    summary = subset.summary()
    assert summary["orders"] > 0
    assert summary["orders"] == summary["failed_cod"]
    assert summary["cod_failure_rate"] == 100
    assert summary["contribution"] == -summary["failed_cod_cost"]
    assert summary["margin"] is None and summary["aov"] is None


def test_discount_and_growth(sample):
    report = sample.select()
    months = report.trend()
    quarters = report.trend("quarter")
    assert len(months) == 12 and len(quarters) == 4
    assert months[0]["sales_growth"] is None
    assert quarters[1]["net"] == sum(r["net"] for r in months[3:6])
    assert months[1]["sales_growth"] == (months[1]["net"] - months[0]["net"]) * 100 / months[0]["net"]
    promo = report.breakdown("promotion")
    assert report.summary()["discounted_net"] == sum(
        r["net"] for r in promo if r["promotion"] != "No promotion")
    assert report.summary()["discount_dependency"] == D(837400)/10590


def test_customers(sample):
    report = sample.select()
    customers = report.customers()
    assert customers["buyers"] == 5840
    assert customers["repeat_rate"] == D(306300)/5840
    assert customers["frequency"] == D(10590)/5840
    assert customers["average_spend"] == report.summary()["net"]/5840
    assert sum(r["contribution"] for r in customers["customers"]) == report.summary()["contribution"]
    assert report.customers(2)["estimated_contribution_ltv"].quantize(D(".01")) == D("1723.14")
    cohorts = report.cohorts()
    assert len(cohorts) == 78
    assert sum(c["size"] for c in cohorts if c["age"] == 0) == customers["buyers"]
    assert all(0 <= c["retention"] <= 100 for c in cohorts)
    assert all(c["retention"] == 100 for c in cohorts if c["age"] == 0)
    december = sample.select(Filters(start=date(2025, 12, 1)))
    assert december.customers()["new_buyers"] < december.customers()["buyers"]
    assert len(december.cohorts()) == 1


def test_empty_and_invalid(sample):
    scope = sample.select(Filters(product_id=999999))
    assert scope.summary()["orders"] == 0 and scope.summary()["aov"] is None
    assert scope.performance() == scope.cohorts() == scope.trend() == []
    assert scope.customers()["repeat_rate"] is None
    with pytest.raises(ValueError):
        scope.customers(0)
    with pytest.raises(ValueError):
        Filters(start=date(2026, 1, 1), end=date(2025, 1, 1))
    with pytest.raises(ValueError):
        Filters(status="typo")


def test_missing_cost_fails_closed(database, sample):
    uid = sample.metadata["dataset_id"]
    with database.connect() as conn:
        conn.execute(sa.text("DELETE FROM shipments WHERE dataset_id=:uid AND shipment_id=1"), {"uid": uid})
        with pytest.raises(ValueError, match="Incomplete"):
            Snapshot(conn, uid)
        conn.rollback()
