"""Import reconciliation, duplicate detection and typed table exports."""
import csv
from datetime import datetime
from decimal import Decimal
from io import BytesIO, StringIO

from openpyxl import Workbook
import sqlalchemy as sa

from app.analytics.engine import Snapshot
from app.db.schema_v1 import datasets, runs
from .load import canonical, digest, persist
from .reconcile import reference
from .sample import IST, TABLES
from .validate import validate


def prepare(rows):
    stamps = [v for records in rows.values() for row in records for v in row.values()
              if isinstance(v, datetime)]
    cutoff = max(stamps, default=datetime(2000, 1, 1, tzinfo=IST))
    upper = datetime(2101, 1, 1, tzinfo=IST)
    if cutoff >= upper:
        raise ValueError("Dates must be in 1900–2100")
    groups = validate(rows, start=datetime(1900, 1, 1, tzinfo=IST), cutoff=cutoff, order_end=upper)
    expected = reference(groups)
    for records in rows.values():
        for row in records:
            for field, value in row.items():
                if isinstance(value, Decimal):
                    row[field] = value.quantize(Decimal(".01"))
    return digest(rows), cutoff, expected


def select_rows(table, uid):
    fields = [c for c in table.c if c.name != "dataset_id"]
    return sa.select(*fields).where(table.c.dataset_id == uid).order_by(*table.primary_key)


def duplicate(conn, rows, signature):
    if conn.scalar(sa.select(datasets.c.dataset_id).where(datasets.c.digest == signature)):
        return True
    # Generator v1 stored decimals at variable scales. Compare typed records for
    # similarly sized legacy samples to catch exported CSV and XLSX round trips.
    candidates = conn.execute(sa.select(datasets.c.dataset_id, runs.c.summary)
                              .join(runs).where(datasets.c.generator_version == "1.0")).all()
    for uid, counts in candidates:
        if counts == {k: len(v) for k, v in rows.items()}:
            for table, records in canonical(rows):
                if conn.execute(select_rows(table, uid)).mappings().all() != records:
                    break
            else:
                return True
    return False


def accept(db, rows, name, synthetic, signature, cutoff, expected):
    def check(conn, uid):
        actual = Snapshot(conn, uid).select().summary()
        if any(actual[k] != value for k, value in expected.items()):
            raise ValueError("Financial reconciliation failed")

    return persist(db, rows, signature, check=check, name=name, synthetic=synthetic,
                   seed=0, generator_version="upload-v1", cutoff=cutoff)


def export_table(conn, table, uid):
    yield [c.name for c in table.c if c.name != "dataset_id"]
    for record in conn.execute(select_rows(table, uid)):
        # Decimal text preserves every paise. Excel has a 15-digit number limit.
        yield [("'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v)
               if isinstance(v, str) else str(v) if isinstance(v, (datetime, Decimal)) else v
               for v in record]


def workbook_bytes(conn, uid):
    book = Workbook(write_only=True)
    for table in TABLES:
        sheet = book.create_sheet(table.name)
        for values in export_table(conn, table, uid):
            sheet.append(values)
    stream = BytesIO()
    book.save(stream)
    return stream.getvalue()


def csv_bytes(conn, uid, table):
    stream = StringIO(newline="")
    csv.writer(stream).writerows(export_table(conn, table, uid))
    return stream.getvalue().encode("utf-8-sig")
