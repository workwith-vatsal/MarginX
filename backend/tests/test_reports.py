"""Read the actual wire formats and compare them with the independent dashboard."""
import csv
from datetime import timezone
from decimal import Decimal as D
from io import BytesIO, StringIO
from zipfile import ZipFile

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pypdf import PdfReader
import pytest

from app.analytics.engine import Filters
from app.analytics.metrics import MONEY
from app.db.connection import database as get_database
from app.main import app
from app.reporting.model import provenance
from app.reporting.tabular import safe


@pytest.fixture(scope="module")
def reports(database, sample):
    path = "/api/v1/datasets/" + str(sample.metadata["dataset_id"]) + "/reports"
    app.dependency_overrides[get_database] = lambda: database
    try:
        with TestClient(app) as client:
            def fetch(kind="", query="", status=200):
                response = client.get(path + ("/"+kind if kind else "") + query)
                assert response.status_code == status
                if status == 200 and kind:
                    assert response.headers["content-disposition"].endswith(kind + '"')
                return response
            yield fetch
    finally:
        app.dependency_overrides.clear()


def csv_rows(data):
    return list(csv.DictReader(StringIO(data.decode("utf-8-sig"))))


def test_utc_database_preserves_indian_cutoff(sample):
    scope = sample.select()
    scope.metadata = dict(scope.metadata, cutoff=scope.metadata["cutoff"].astimezone(timezone.utc))
    assert provenance(scope)["cutoff"] == "2026-01-22T00:00:00+05:30"


def test_preview(reports, sample):
    report = reports().json()["data"]
    assert report["source"]["origin"] == "Synthetic"
    assert report["source"]["digest"] == sample.metadata["digest"]
    assert D(report["observed"]) == D("519258.87")
    assert len(report["issues"]) == 10
    assert report["customers"]["buyers"] == 5840
    assert len(report["months"]) == 12


def test_pdf(reports):
    pdf = PdfReader(BytesIO(reports("pdf").content))
    assert len(pdf.pages) == 3
    pages = [p.extract_text() for p in pdf.pages]
    assert all("SYNTHETIC DATA" in p for p in pages)
    for value in ["19,874,152.00", "6,805,013.75", "4,982,802.66", "25.07%", "12.73%", "16.01%"]:
        assert value in pages[0]
    assert "519,258.87" in pages[1] and "149,408.00" in pages[1]
    assert "Canvas backpack" in pages[2] and "Maharashtra" in pages[2] and "3,063" in pages[2]


def test_csv(reports, sample):
    rows = csv_rows(reports("csv").content)
    metrics = {r["field"]: r["value"] for r in rows if r["section"] == "Overview"}
    for key, value in sample.select().summary().items():
        assert D(metrics[key]) == value
    for section in ("Products", "Regions", "Months", "Segments"):
        assert sum(D(r["value"]) for r in rows if r["section"] == section and
                   r["field"] == "contribution") == D(metrics["contribution"])
    assert any(r["section"] == "Findings" and r["field"] == "action" for r in rows)


def test_excel(reports, sample):
    book = load_workbook(BytesIO(reports("xlsx").content))
    assert len(book.sheetnames) == 9
    assert all(c.data_type != "f" for sheet in book for row in sheet for c in row)
    overview = {k.lower().replace(" ", "_"): v for k, v in
                book["Overview"].iter_rows(min_row=4, values_only=True)}
    for k in MONEY:
        assert D(str(overview[k])) == sample.select().summary()[k]
    assert overview["margin"] == pytest.approx(.2507177493661113)
    assert overview["observed"] == 519258.87
    assert book["Findings"].max_row == 13
    for name in ["Months", "Regions", "Products", "Segments"]:
        rows = list(book[name].iter_rows(min_row=3, values_only=True))
        for key in MONEY:
            index = rows[0].index(key.replace("_", " ").title())
            assert sum(D(str(row[index])) for row in rows[1:]) == D(str(overview[key]))


@pytest.mark.parametrize("product", [None, 1])
def test_star_schema(reports, sample, product):
    query = "?product_id=1" if product else ""
    baseline = sample.select(Filters(product_id=product)).summary()
    with ZipFile(BytesIO(reports("zip", query).content)) as archive:
        assert archive.testzip() is None
        tables = {name[:-4]: csv_rows(archive.read(name)) for name in archive.namelist()
                  if name.endswith(".csv")}
        assert len(tables) == 7
        assert "Monthly Revenue Growth" in archive.read("Measures.dax").decode()
    lines = tables["FactLine"]
    assert len({(r["order_id"], r["line_no"]) for r in lines}) == len(lines)
    assert len(tables["FactOrder"]) == baseline["orders"]
    if not product:
        assert len(lines) == 15975 and len(tables["DimDate"]) == 365
    for name, key in [("Product","product_id"), ("Customer","customer_id"), ("Location","location_id"),
                      ("Date","day"), ("Dataset","dataset_id")]:
        values = [r[key] for r in tables["Dim"+name]]
        assert len(values) == len(set(values))
        assert {r[key] for r in lines} <= set(values)
    for facts in [lines, tables["FactOrder"]]:
        for k in MONEY:
            assert sum(D(r[k]) for r in facts) == baseline[k]
        for field, k in [("delivered","delivered"), ("returned","returned"),
                         ("cod_attempt","cod_attempts"), ("failed_cod","failed_cod")]:
            assert len({r["order_id"] for r in facts if r[field] == "True"}) == baseline[k]
        assert all(D(r["gross"])-D(r["discounts"])-D(r["refunds"])-D(r["cogs"])
                   -D(r["freight"])-D(r["fulfilment"])-D(r["fees"]) == D(r["contribution"])
                   for r in facts)


def test_failed_cod_no_sales(reports):
    query = "?status=failed&method=cod"
    pdf = PdfReader(BytesIO(reports("pdf", query).content))
    page = pdf.pages[0].extract_text()
    assert "-149,408.00" in page and "100.00%" in page and "n/a" in page
    book = load_workbook(BytesIO(reports("xlsx", query).content))
    metrics = dict(book["Overview"].iter_rows(min_row=4, values_only=True))
    assert metrics["Margin"] is None and metrics["AOV"] is None
    assert metrics["COD failure rate"] == 1 and metrics["Contribution"] == -149408


def test_filtered_and_empty(reports):
    query = "?product_id=1"
    pdf = PdfReader(BytesIO(reports("pdf", query).content))
    assert "322,794.52" in pdf.pages[0].extract_text()
    assert "product_id=1" in pdf.pages[0].extract_text()
    for kind in ["csv", "xlsx", "zip", "pdf"]:
        reports(kind, "?product_id=999999", 422)
    reports("exe", status=422)
    assert safe(" =1+1").startswith("'") and safe(D("-12.34")) == D("-12.34")
