from decimal import Decimal as D

from fastapi.testclient import TestClient
import pandas as pd
import pytest

from app.analytics.engine import Analysis, Filters
from app.analytics.leakage import leakage
from app.analytics.scenarios import Scenario, simulate
from app.datasets.sample import generate
from app.datasets.validate import validate
from app.db.connection import database as get_database
from app.main import app


def test_attribution_against_raw_events(sample):
    expected = dict.fromkeys(("returns", "cod", "shipping", "fees", "fulfilment", "discounts"), D(0))
    flagged = set()
    for oid, order in validate(generate()).items():
        header = order["orders"][0]
        freight = sum(s["freight"] for s in order["shipments"])
        handling = sum(s["fulfilment"] for s in order["shipments"])
        fees = sum(p["fee"] for p in order["payments"])
        before = sum(expected.values()) - expected["discounts"]
        if header["status"] == "failed" and header["method"] == "cod":
            expected["cod"] += freight + handling + fees
        if header["status"] in ("delivered", "returned"):
            expected["shipping"] += max(0, freight - 100)
            expected["fulfilment"] += max(0, handling - 24)
            discounts = {r["line_no"]: r["amount"] for r in order["discounts"]}
            returned = {r["line_no"]: r for r in order["returns"]}
            paid = D(0)
            for line in order["order_items"]:
                qty = line["quantity"]
                price = line["unit_price"]
                discount = discounts.get(line["line_no"], 0)
                ret = returned.get(line["line_no"], {})
                qty_back = ret.get("quantity", 0)
                paid += price * qty - discount
                expected["returns"] += line["unit_cost"] * qty_back - ret.get("recovered", 0)
                expected["discounts"] += max(0, D(discount)/qty - price*D(".15")) * (qty - qty_back)
            expected["fees"] += max(0, fees - paid/50)
        if sum(expected.values()) - expected["discounts"] > before:
            flagged.add(oid)
    report = leakage(sample.select())
    actual = {row["code"]: row for row in report["issues"]}
    assert len(actual) == 10
    for code, amount in expected.items():
        assert actual[code]["impact"] == amount.quantize(D(".01"))
    assert actual["cod"]["impact"] == report["baseline"]["failed_cod_cost"] == 149408
    assert actual["products"]["groups"][0]["label"] == "Pulse earbuds"
    assert actual["products"]["impact"] == D("493778.72")
    assert actual["cancellations"]["impact"] == D("244932.13")
    assert report["observed"] == D("519258.87")
    assert report["observed_orders"] == len(flagged)
    assert report["observed"] == sum(r["impact"] for r in actual.values() if r["kind"] == "observed")


def test_identity_and_cost_changes(sample):
    scope = sample.select()
    b = scope.summary()
    controls = simulate(scope)["inputs"]
    cases = [Scenario(name="Identity", **controls), Scenario(name="Freight", shipping=80),
             Scenario(name="Free processing", fee_change=-100), Scenario(name="Cost inflation", cost_change=4)]
    identity, freight, processing, cost = simulate(scope, cases)["estimates"]
    for key in ("gross", "net", "discounts", "refunds", "cogs", "freight", "fulfilment",
                "fees", "gross_profit", "contribution", "margin", "delivered", "returned", "failed_cod"):
        assert identity[key] == b[key]
    assert identity["delta"] == identity["change_pct"] == 0
    assert freight["delta"] == 1086728 - 11496 * 80 == 167048
    assert freight["contribution"] == D("5149850.66")
    assert processing["delta"] == b["fees"]
    assert cost["delta"] == D("-522765.53")
    assert scope.summary() == b


def fixture():
    # One kept, one fully returned, one failed and one cancelled COD order.
    records = []
    for i, (status, gross, discount, refund, cogs, freight, handling, fees) in enumerate([
        ("delivered", 1000, 100, 0, 500, 60, 20, 10),
        ("returned", 500, 50, 450, 50, 90, 30, 10),
        ("failed", 0, 0, 0, 0, 70, 20, 0),
        ("cancelled", 0, 0, 0, 0, 0, 0, 0),
    ]):
        net = gross - discount - refund
        records.append(dict(order_id=i, customer_id=i, status=status, delivered=i < 2, cod_attempt=i < 3,
                            gross=D(gross), discounts=D(discount), refunds=D(refund), cogs=D(cogs),
                            recovered=D(200 if i == 1 else 0), units=int(i < 2), units_returned=int(i == 1),
                            gross_profit=D(net-cogs), net=D(net), freight=D(freight), fulfilment=D(handling),
                            fees=D(fees), contribution=D(net-cogs-freight-handling-fees)))
    return Analysis(pd.DataFrame(records), {}, Filters())


def test_outcome_mix_and_joint_effects():
    scope = fixture()
    assert scope.summary()["contribution"] == 40
    cases = [Scenario(name="No returns", return_rate=0),
             Scenario(name="No COD failures", cod_failure_rate=0),
             Scenario(name="No discounts", discount_rate=0),
             Scenario(name="Combined", discount_rate=20, return_rate=0, cod_failure_rate=0,
                      shipping=40, cost_change=-10, fee_change=-50)]
    kept, delivered, price, combined = simulate(scope, cases)["estimates"]
    assert kept["contribution"] == 2*310 - 90
    assert delivered["contribution"] == (310-180)*D("1.5")
    assert price["refunds"] == 500 and price["delta"] == 100
    assert combined["contribution"] == 3*(800-450-40-20-5)
    assert combined["change_pct"] == (combined["contribution"] - 40)*100/40


def test_edge_scopes(sample):
    empty = sample.select(Filters(product_id=999999))
    assert leakage(empty)["observed"] == 0
    assert simulate(empty, [Scenario(name="Empty")])["estimates"][0]["change_pct"] is None
    failed = sample.select(Filters(method="cod", status="failed"))
    assert leakage(failed)["observed"] == 149408
    assert simulate(failed, [Scenario(name="No freight", shipping=0)])["estimates"][0]["change_pct"] > 0
    with pytest.raises(ValueError, match="Insufficient"):
        simulate(failed, [Scenario(name="Invalid", cod_failure_rate=0)])
    zero = simulate(fixture(), [Scenario(name="Giveaway", discount_rate=100)])["estimates"][0]
    assert zero["net"] == 0 and zero["margin"] is None


def test_decision_routes(sample, database):
    path = "/api/v1/datasets/" + str(sample.metadata["dataset_id"])
    app.dependency_overrides[get_database] = lambda: database
    try:
        with TestClient(app) as client:
            overview = client.get(path+"/overview").json()["data"]
            for route in ("/leakage", "/scenarios"):
                assert client.get(path+route).json()["data"]["baseline"] == overview
            cases = [dict(name="Baseline"), dict(name="Rate", shipping=80)]
            res = client.post(path+"/scenarios", json={"scenarios": cases})
            assert res.status_code == 200
            result = res.json()["data"]
            assert result["baseline"] == overview
            assert result["estimates"][0]["contribution"] == overview["contribution"]
            assert result["estimates"][1]["delta"] == "167048.00"
            for invalid in ([], [{"name":"X","return_rate":101}], [{"name":"X","shipping":-1}],
                            [{"name":"X","unknown":1}], cases*3,
                            [{"name": "Rate"}, {"name": "  rate "}]):
                assert client.post(path+"/scenarios", json={"scenarios":invalid}).status_code == 422
            scope = sample.select(Filters(product_id=1))
            response = client.get(path+"/leakage?product_id=1").json()["data"]
            assert D(response["baseline"]["contribution"]) == scope.summary()["contribution"]
    finally:
        app.dependency_overrides.clear()
