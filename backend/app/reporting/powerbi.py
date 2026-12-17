"""Export a single filtered snapshot, preserving order and line grain."""
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from app.analytics.metrics import MONEY
from .model import provenance
from .tabular import csv_data

PROJECT = Path(__file__).resolve().parents[3]
ORDER_KEYS = ["dataset_id", "order_id", "day", "customer_id", "location_id", "method", "status",
              "delivered", "cod_attempt"]
AMOUNTS = ["units", "units_returned", *MONEY]


def calendar(first, last):
    day = date(first.year, 1, 1)
    while day.year <= last.year:
        yield day, day.year, (day.month-1)//3+1, day.month, day.strftime("%Y-%m")
        day += timedelta(days=1)


def package(scope):
    data = scope.lines.copy()
    data["dataset_id"] = str(scope.metadata["dataset_id"])
    data["returned"] = data.units_returned > 0
    data["failed_cod"] = data.cod_attempt & (data.status == "failed")
    orders = data.groupby("order_id", sort=False, as_index=False).agg({
        **{k: "first" for k in ORDER_KEYS if k != "order_id"},
        "returned": "any", "failed_cod": "any", **{k: "sum" for k in AMOUNTS}})
    common = ORDER_KEYS + ["returned", "failed_cod"]
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        def write(name, frame, fields):
            archive.writestr(name + ".csv", csv_data(fields, frame[fields].itertuples(index=False, name=None)))

        write("FactLine", data, common + ["line_no", "product_id", "promotion", "reason"] + AMOUNTS)
        write("FactOrder", orders, common + AMOUNTS)
        for name, fields in (("Product", ["product_id", "sku", "product", "category"]),
                             ("Location", ["location_id", "state", "city"]),
                             ("Customer", ["customer_id", "first_day", "segment"])):
            dim = data.drop_duplicates(fields[0]).copy()
            dim["first_day"] = dim.first_day.fillna("")
            write("Dim"+name, dim, fields)
        source = provenance(scope)
        archive.writestr("DimDataset.csv", csv_data(source.keys(), [source.values()]))
        archive.writestr("DimDate.csv", csv_data(["day", "year", "quarter", "month", "year_month"],
                                                calendar(data.day.min(), data.day.max())))
        archive.writestr("Measures.dax", (PROJECT / "powerbi/Measures.dax").read_bytes())
        archive.writestr("POWER_BI_GUIDE.md", (PROJECT / "docs/POWER_BI_GUIDE.md").read_bytes())
    return output.getvalue()
