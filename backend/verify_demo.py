"""Read-only seed 42 cross-check through Vite. Run after both servers start."""
import csv
from decimal import Decimal as D
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import ZipFile

import httpx
from openpyxl import load_workbook
from pypdf import PdfReader

DIGEST = "dfe8528372be36359da67d11d502426519f28a8383580e698e1c256abee2b014"
SOURCE = Path(__file__).resolve().parents[1] / "data" / "synthetic-2025" / DIGEST


def read(name):
    with (SOURCE / f"{name}.csv").open(encoding="utf8", newline="") as stream:
        return list(csv.DictReader(stream))


def reference():
    """Compute directly from source CSVs, independently of the SQL views and app."""
    orders = read("orders")
    delivered = {r["order_id"] for r in orders if r["status"] in ("delivered", "returned")}
    failed = {r["order_id"] for r in orders if r["status"] == "failed"}
    cod = {r["order_id"] for r in orders if r["method"] == "cod" and r["status"] != "cancelled"}
    items = [r for r in read("order_items") if r["order_id"] in delivered]
    returns, shipments, payments = read("returns"), read("shipments"), read("payments")

    def amounts(name):
        return {(r["order_id"], r["line_no"]): D(r["amount"]) for r in read(name)}

    discounts, refunds = amounts("discounts"), amounts("refund_lines")
    prices = {(r["order_id"], r["line_no"]): int(r["quantity"]) * D(r["unit_price"]) for r in items}
    gross = sum(prices.values())
    discount, refund = sum(discounts.values()), sum(refunds.values())
    net = gross - discount - refund
    recovered = sum(D(r["recovered"]) for r in returns)
    cogs = sum(int(r["quantity"]) * D(r["unit_cost"]) for r in items) - recovered
    freight = sum(D(r["freight"]) for r in shipments)
    handling = sum(D(r["fulfilment"]) for r in shipments)
    fees = sum(D(r["fee"]) for r in payments)
    contribution = net - cogs - freight - handling - fees
    lost = cod & failed
    cost = sum(D(r["freight"]) + D(r["fulfilment"]) for r in shipments if r["order_id"] in lost)
    cost += sum(D(r["fee"]) for r in payments if r["order_id"] in lost)
    returned = len({r["order_id"] for r in returns})
    promoted = {key for key, value in discounts.items() if value > 0}
    num = len({oid for oid, _ in promoted})
    count = len(delivered)
    return dict(
        gross=gross, discounts=discount, refunds=refund, net=net, recovered=recovered,
        cogs=cogs, gross_profit=net-cogs, freight=freight, fulfilment=handling, fees=fees,
        contribution=contribution, orders=len(orders), delivered=count,
        units=sum(int(r["quantity"]) for r in items),
        units_returned=sum(int(r["quantity"]) for r in returns), returned=returned,
        failed=len(failed), cancelled=len(orders)-count-len(failed), cod_attempts=len(cod),
        failed_cod=len(lost), failed_cod_cost=cost, discounted_orders=num,
        discounted_net=sum(prices[k]-discounts[k]-refunds.get(k, 0) for k in promoted),
        discount_rate=discount*100/gross, discount_dependency=D(num)*100/count,
        return_rate=D(returned)*100/count, cod_failure_rate=D(len(lost))*100/len(cod),
        delivery_failure_rate=D(len(failed))*100/(count+len(failed)),
        margin=contribution*100/net, aov=net/count,
    )


def check(actual, expected, source):
    if actual != expected:
        raise ValueError(f"{source}: expected {expected}, got {actual}")


def rows(content):
    return csv.DictReader(StringIO(content.decode("utf-8-sig")))


def verify(client):
    expected = reference()
    check(expected["contribution"], D("4982802.66"), "seed contribution")
    offset = 0
    while True:
        page = client.get("datasets", params={"limit": 250, "offset": offset}).raise_for_status().json()
        sample = next((r for r in page["items"] if r["digest"] == DIGEST and r["synthetic"]), None)
        if sample:
            break
        offset += len(page["items"])
        if not page["items"] or offset >= page["total"]:
            raise ValueError("Load the original synthetic sample first")
    path = "datasets/" + sample["dataset_id"] + "/"

    def get(route):
        return client.get(path + route).raise_for_status()

    for route in ("overview", "reports", "leakage", "scenarios"):
        data = get(route).json()["data"]
        baseline = data if route == "overview" else data["baseline"]
        check(set(baseline), set(expected), route)
        for key, value in expected.items():
            check(D(baseline[key]), value, route + "/" + key)
        if route in ("reports", "leakage"):
            check(D(data["observed"]), D("519258.87"), route)
            check(data["observed_orders"], 8704, route)
    print(len(expected), "metrics matched across overview, reports, leakage and scenarios")

    plans = [{"name": "Current"}, {"name": "Shipping", "shipping": 80}]
    estimates = client.post(path + "scenarios", json={"scenarios": plans}).raise_for_status().json()
    before, after = estimates["data"]["estimates"]
    check(D(before["contribution"]), expected["contribution"], "unchanged")
    savings = expected["freight"] - 80 * (expected["delivered"] + expected["failed"])
    check(D(after["delta"]), savings, "shipping delta")
    check(D(after["contribution"]), expected["contribution"] + savings, "shipping contribution")
    duplicate = client.post(path + "scenarios", json={"scenarios": [plans[0], {"name": " current "}]})
    check(duplicate.status_code, 422, "duplicate names")

    summary = {r["field"]: r["value"] for r in rows(get("reports/csv").content)
               if r["section"] == "Overview"}
    for key, value in expected.items():
        check(D(summary[key]), value, "CSV " + key)
    pdf = PdfReader(BytesIO(get("reports/pdf").content))
    book = load_workbook(BytesIO(get("reports/xlsx").content), read_only=True)
    values = dict(book["Overview"].iter_rows(min_row=4, values_only=True))
    with ZipFile(BytesIO(get("reports/zip").content)) as archive:
        for fact in ("FactLine", "FactOrder"):
            records = list(rows(archive.read(fact + ".csv")))
            check(len(records), 15975 if fact == "FactLine" else 12000, fact)
            for key in ("net", "gross_profit", "contribution"):
                check(sum(D(r[key]) for r in records), expected[key], fact + "/" + key)
    for key in ("net", "gross_profit", "contribution"):
        label = key.replace("_", " ").capitalize()
        check(D(str(values[label])), expected[key], "XLSX " + key)
        check(f"{expected[key]:,.2f}" in pdf.pages[0].extract_text(), True, "PDF " + key)
    print("Scenario identity, shipping, duplicate rejection and four live exports verified")


if __name__ == "__main__":
    with httpx.Client(base_url="http://127.0.0.1:5173/api/v1/", timeout=120, trust_env=False) as client:
        verify(client)
