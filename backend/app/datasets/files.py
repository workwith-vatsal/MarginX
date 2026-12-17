"""Bounded, non-executing CSV and OOXML readers for the MarginX snapshot format."""
import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO, StringIO
from pathlib import PurePath
import re
from zipfile import ZipFile

from openpyxl import load_workbook
from openpyxl.xml import DEFUSEDXML

from .sample import IST, TABLES
from .validate import require

COLUMNS = {t.name: {c.name: c.type.python_type for c in t.c if c.name != "dataset_id"}
           for t in TABLES}
MAX_BYTES = 12 * 1024 * 1024
MAX_ROWS = 150_000
MAX_COLUMNS = 24
MAX_EXPANDED = 64 * 1024 * 1024


def excel_rows(sheet):
    # Ignore inaccurate cached dimensions, including falsely small ranges.
    sheet.reset_dimensions()
    for cells in sheet.rows:
        require(len(cells) <= MAX_COLUMNS, sheet.title, "too many columns")
        for cell in cells:
            require(cell.data_type not in ("f", "e"), sheet.title, "formula or error cell")
        yield [cell.value for cell in cells]


def workbook(content):
    require(DEFUSEDXML and content.startswith(b"PK\x03\x04"), "xlsx", "invalid workbook")
    with ZipFile(BytesIO(content)) as archive:
        entries = archive.infolist()
        require(len(entries) <= 128 and sum(e.file_size for e in entries) <= MAX_EXPANDED,
                "xlsx", "expanded size or entry count exceeded")
        require(len(set(archive.namelist())) == len(entries), "xlsx", "duplicate archive entries")
        for entry in entries:
            path = entry.filename.lower()
            require(path.endswith((".xml", ".rels")) and "externallinks/" not in path
                    and "embeddings/" not in path and "macrosheets/" not in path,
                    "xlsx", "only plain workbooks are supported")
        types = archive.read("[Content_Types].xml").lower()
        require(b"macroenabled" not in types and b"spreadsheetml.sheet.main+xml" in types,
                "xlsx", "unsupported workbook type")
    book = load_workbook(BytesIO(content), read_only=True, data_only=False, keep_links=False)
    try:
        require(len(book.worksheets) == len(book.sheetnames), "xlsx", "unsupported sheet")
        for sheet in book.worksheets:
            yield sheet.title, excel_rows(sheet)
    finally:
        book.close()


def sources(files):
    require(1 <= len(files) <= len(TABLES), "upload", "expected CSV tables or one XLSX")
    for filename, content in files:
        path = PurePath(filename)
        if path.suffix.lower() == ".xlsx" and len(files) == 1:
            yield from workbook(content)
        elif path.suffix.lower() == ".csv":
            require(b"\x00" not in content, "csv", "binary content")
            yield path.stem, csv.reader(StringIO(content.decode("utf-8-sig"), newline=""), strict=True)
        else:
            raise ValueError("Expected CSV files or one XLSX workbook")


def parse_value(value, kind):
    if value is None or not str(value).strip():
        raise ValueError("missing")
    text = str(value).strip()
    if kind is datetime:
        stamp = datetime.fromisoformat(text)
        if stamp.tzinfo is None:
            raise ValueError("timestamp requires UTC offset")
        return stamp.astimezone(IST)
    if kind is Decimal:
        if not re.fullmatch(r"[0-9]{1,16}(?:\.[0-9]{1,2})?", text):
            raise ValueError("expected non-negative amount with at most two decimals")
        return Decimal(text)
    if kind is int:
        if not re.fullmatch(r"[0-9]{1,10}", text):
            raise ValueError("expected integer ID or quantity")
        return int(text)
    if text.startswith(("=", "+", "-", "@")) or any(ord(c) < 32 for c in text):
        raise ValueError("unsafe text")
    return text


def parse(files, mapping):
    rows, preview, errors = {}, {}, []
    total = 0
    for name, reader in sources(files):
        require(name in COLUMNS and name not in rows, "upload", "unknown or duplicate table")
        expected = COLUMNS[name]
        header = next(reader, [])
        require(0 < len(header) <= MAX_COLUMNS and all(
            isinstance(h, str) and h.strip() and len(h) <= 100 for h in header), name, "bad header")
        header = [h.strip() for h in header]
        aliases = mapping.get(name, {})
        fields = [aliases.get(h, h) for h in header]
        require(set(aliases) <= set(header), name, "unknown mapping source")
        require(len(fields) == len(set(fields)), name, "duplicate column")
        missing = {key: 0 for key in fields}
        samples = []
        records = rows[name] = []
        preview[name] = dict(columns=header, expected=list(expected), missing=missing,
                             sample=samples, count=0)
        if set(fields) != set(expected):
            errors.append(dict(table=name, row=1, error="columns must match expected fields"))
        seen = set()
        keys = [c.name for t in TABLES if t.name == name for c in t.primary_key if c.name != "dataset_id"]
        for i, values in enumerate(reader, 2):
            total += 1
            require(total <= MAX_ROWS, name, "total row limit exceeded")
            require(len(values) == len(header), name, f"row {i} has wrong width")
            require(all(len(str(v)) <= 256 for v in values), name, f"row {i} cell too long")
            preview[name]["count"] += 1
            if i <= 6:
                samples.append(dict(zip(header, values)))
            row = {}
            for key, value in zip(fields, values):
                if value is None or not str(value).strip():
                    missing[key] += 1
                if key not in expected:
                    continue
                try:
                    row[key] = parse_value(value, expected[key])
                except (ValueError, InvalidOperation, OverflowError):
                    errors.append(dict(table=name, row=i, field=key,
                                       error=f"missing or invalid {expected[key].__name__}"))
            if all(k in row for k in keys):
                pk = tuple(row[k] for k in keys)
                if pk in seen:
                    errors.append(dict(table=name, row=i, error="duplicate primary key"))
                seen.add(pk)
            records.append(row)
            require(len(errors) <= 1000, name, "more than 1000 errors, correct source and retry")
    require(set(mapping) <= set(rows), "mapping", "unknown table")
    absent = sorted(set(COLUMNS) - set(rows))
    if absent:
        errors.append(dict(error="missing tables", tables=absent))
    return rows, preview, errors
