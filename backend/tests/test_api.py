import csv
from datetime import date
from decimal import Decimal
from io import BytesIO, StringIO
import json
from uuid import uuid4

from fastapi.testclient import TestClient
from openpyxl import Workbook
import pytest

from app.analytics.engine import Filters
from app.datasets.files import COLUMNS, MAX_BYTES
from app.datasets.sample import generate
from app.db.connection import database as get_database
from app.main import app

ROOT = "/api/v1/datasets"


@pytest.fixture
def client(database):
    app.dependency_overrides[get_database] = lambda: database
    try:
        with TestClient(app) as http:
            yield http
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def path(sample):
    return f"{ROOT}/{sample.metadata['dataset_id']}"


def wire(data):
    return json.loads(json.dumps(data, default=str))


def test_overview(client, sample, path):
    res = client.get(path + "/overview")
    assert res.status_code == 200 and res.headers["X-Request-ID"]
    body = res.json()
    assert body["currency"] == "INR" and body["dataset"]["synthetic"]
    assert body["data"] == wire(sample.select().summary())
    assert Decimal(body["data"]["contribution"]) == Decimal("4982802.66")


@pytest.mark.parametrize("route,method,arg", [
    ("sales?interval=quarter", "trend", "quarter"),
    ("sales", "trend", "month"),
    ("products", "performance", "product"),
    ("products?level=category", "performance", "category"),
    ("regions", "performance", "state"),
    ("regions?level=city", "performance", "city"),
    ("breakdown/promotion", "breakdown", "promotion"),
    ("breakdown/reason", "breakdown", "reason"),
    ("breakdown/segment", "breakdown", "segment"),
    ("breakdown/buyer_type", "breakdown", "buyer_type"),
    ("breakdown/status", "breakdown", "status"),
    ("breakdown/method", "breakdown", "method"),
])
def test_breakdowns(client, path, sample, route, method, arg):
    response = client.get(f"{path}/{route}")
    assert response.status_code == 200
    if route == "products":
        assert type(response.json()["data"]["items"][0]["product_id"]) is int
    assert response.json()["data"]["items"] == wire(getattr(sample.select(), method)(arg))


def test_pagination(client, path, sample):
    summary = sample.select().customers(2)
    records = summary.pop("customers")
    data = client.get(path + "/customers?offset=5&limit=3&lifetime_windows=2").json()["data"]
    assert data.pop("customers") == dict(total=len(records), limit=3, offset=5, items=wire(records[5:8]))
    assert data == wire(summary)
    cohorts = client.get(path + "/cohorts?limit=100").json()["data"]
    assert cohorts["items"] == wire(sample.select().cohorts())


def test_filters_and_errors(client, path, sample):
    params = dict(start="2025-10-01", end="2025-12-31", state="Maharashtra",
                  method="cod", product_id=1)
    expected = sample.select(Filters(date(2025, 10, 1), date(2025, 12, 31),
                                     state="Maharashtra", method="cod", product_id=1))
    assert client.get(path + "/overview", params=params).json()["data"] == wire(expected.summary())
    assert client.get(path + "/overview?city=unknown").json()["data"]["margin"] is None
    assert client.get(path + "/overview?start=2025-02-01&end=2025-01-01").status_code == 422
    assert client.get(path + "/products?limit=251").status_code == 422
    assert client.get(path + "/regions?level=typo").status_code == 422
    assert client.get(f"{ROOT}/{uuid4()}/overview").status_code == 404
    assert client.get(path + "/tables/unknown").status_code == 404
    assert client.get(path + "/tables/orders?limit=1").json()["total"] == 12000
    assert client.get(path).json()["counts"]["order_items"] == 15975


def csv_files(rows, rename=False):
    files = []
    for name, records in rows.items():
        stream = StringIO(newline="")
        writer = csv.DictWriter(stream, list(COLUMNS[name]))
        writer.writeheader()
        writer.writerows(records)
        data = stream.getvalue()
        if rename and name == "orders":
            data = data.replace("order_id", "Sale ID", 1)
        files.append(("files", (name + ".csv", data, "text/csv")))
    return files


def excel_file(rows):
    book = Workbook(write_only=True)
    for name, records in rows.items():
        sheet = book.create_sheet(name)
        sheet.append(list(COLUMNS[name]))
        for row in records:
            sheet.append([str(row[k]) for k in COLUMNS[name]])
    stream = BytesIO()
    book.save(stream)
    return [("files", ("batch.xlsx", stream.getvalue()))]


def test_csv_lifecycle(client, path):
    files = csv_files(generate(63), rename=True)
    metadata = dict(name="Synthetic batch", synthetic="true",
                    mapping=json.dumps({"orders": {"Sale ID": "order_id"}}))
    preview = client.post(ROOT + "/preview", files=files, data=metadata).json()
    assert preview["valid"] and preview["tables"]["orders"]["count"] == 63
    response = client.post(ROOT, files=files, data=metadata)
    assert response.status_code == 201, response.text[:400]
    uid = response.json()["dataset_id"]
    item = f"{ROOT}/{uid}"
    assert client.get(item + "/overview").json()["data"]["orders"] == 63
    assert client.post(ROOT, files=files, data=metadata).status_code == 409
    assert client.get(item + "/export?table=orders").text.count("\n") == 64
    book = client.get(item + "/export")
    assert book.status_code == 200
    xlsx = [("files", ("export.xlsx", book.content))]
    assert client.post(ROOT + "/preview", files=xlsx).json()["duplicate"]
    assert client.delete(item + "?confirm_digest=wrong").status_code == 409
    assert client.delete(item, params={"confirm_digest": preview["digest"]}).status_code == 204
    assert client.get(item).status_code == 404
    assert client.get(path).status_code == 200
    runs = client.get("/api/v1/imports").json()["items"]
    assert any(r["digest"] == preview["digest"] and r["status"] == "accepted"
               and r["dataset_id"] is None for r in runs)
    assert any(r["status"] == "duplicate" for r in runs)


def test_workbook(client):
    rows = generate(87)
    for records in rows.values():
        for row in records:
            for key, value in row.items():
                if hasattr(value, "year"):
                    row[key] = value.replace(year=value.year-1)
    response = client.post(ROOT, files=excel_file(rows), data=dict(name="Earlier year", synthetic=True))
    assert response.status_code == 201, response.text[:400]
    url = f"{ROOT}/{response.json()['dataset_id']}"
    assert client.get(url + "/sales").json()["data"]["items"][0]["period"].startswith("2024")


def test_validation(client):
    rows = generate(100)
    rows["orders"].append(rows["orders"][0])
    rows["order_items"][0]["unit_cost"] = ""
    files = csv_files(rows)
    preview = client.post(ROOT + "/preview", files=files).json()
    assert not preview["valid"] and preview["tables"]["order_items"]["missing"]["unit_cost"] == 1
    assert any("duplicate" in error["error"] for error in preview["errors"])
    before = client.get(ROOT).json()["total"]
    assert client.post(ROOT, files=files, data=dict(name="bad", synthetic=True)).status_code == 422
    assert client.get(ROOT).json()["total"] == before
    assert client.get("/api/v1/imports").json()["items"][0]["status"] == "rejected"
    rows = generate(100)
    rows["products"][0]["name"] = "=1+1"
    assert not client.post(ROOT + "/preview", files=excel_file(rows)).json()["valid"]
    assert not client.post(ROOT + "/preview", files=csv_files(rows)).json()["valid"]
    assert client.post(ROOT, files={"files": ("orders.exe", b"abc")},
                       data=dict(name="bad", synthetic=True)).status_code == 422
    assert client.post(ROOT + "/preview", files={"files": ("orders.csv", b"x"*(MAX_BYTES+70000))}).status_code == 413


def test_rollback(client, database, monkeypatch):
    def mismatch(*args):
        return {"net": Decimal("-1")}

    monkeypatch.setattr("app.datasets.exchange.reference", mismatch)
    before = client.get(ROOT).json()["total"]
    response = client.post(ROOT, files=csv_files(generate(105)), data=dict(name="fail", synthetic=True))
    assert response.status_code == 422
    assert "reconciliation" in response.text
    assert client.get(ROOT).json()["total"] == before


def test_openapi(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert "post" in paths[ROOT]
    assert "delete" in paths[ROOT + "/{dataset_id}"]
    assert client.get(ROOT + "/schema").json()["orders"]["ordered_at"] == "datetime"


def test_incomplete_preview(client):
    response = client.post(ROOT + "/preview", files={"files": ("orders.csv", "Sale ID\n1\n")})
    body = response.json()
    assert response.status_code == 200 and not body["valid"]
    assert body["tables"]["orders"]["columns"] == ["Sale ID"]
    assert "order_id" in body["tables"]["orders"]["expected"]
    assert any("products" in error.get("tables", []) for error in body["errors"])


@pytest.mark.parametrize("table,field,value", [
    ("orders", "ordered_at", "2025-02-30T10:00:00+05:30"),
    ("orders", "customer_id", 999999),
    ("payments", "principal", "12345678.12"),
    ("refund_lines", "amount", "1000000"),
])
def test_invalid_snapshot_rejected(client, table, field, value):
    rows = generate(100)
    rows[table][0][field] = value
    response = client.post(ROOT, files=csv_files(rows), data=dict(name="invalid", synthetic=True))
    assert response.status_code == 422 and response.json()["detail"][0]["error"]
