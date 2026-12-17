from hashlib import sha256
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, TypeAdapter, ValidationError
import sqlalchemy as sa

from app.datasets.exchange import accept, csv_bytes, duplicate, prepare, select_rows, workbook_bytes
from app.datasets.files import COLUMNS, MAX_BYTES, parse
from app.datasets.load import DuplicateSnapshot
from app.datasets.sample import TABLES
from app.db.schema_v1 import datasets, runs
from .common import Database, Page, Paging

router = APIRouter(tags=["Datasets"])
TABLE_MAP = {t.name: t for t in TABLES}
MAPPING = TypeAdapter(dict[str, dict[str, str]])


class UploadResult(BaseModel):
    valid: bool
    duplicate: bool = False
    digest: str | None = None
    tables: dict[str, Any]
    errors: list[dict[str, Any]]
    dataset_id: UUID | None = None


def process(db, files, mapping, *, name=None, synthetic=None):
    raw = [(file.filename or "", file.file.read(MAX_BYTES + 1)) for file in files]
    if sum(len(data) for _, data in raw) > MAX_BYTES:
        raise HTTPException(413, "Upload too large")
    signature = sha256(b"".join(data for _, data in raw)).hexdigest()
    preview, errors = {}, []
    repeated = False
    uid = None
    try:
        aliases = MAPPING.validate_json(mapping)
        rows, preview, errors = parse(raw, aliases)
    except ValidationError:
        errors.append({"error": "Expected a JSON mapping of table to source and target names"})
    except (UnicodeError, OverflowError):
        errors.append({"error": "Invalid file encoding or value"})
    except ValueError as exc:
        errors.append({"error": str(exc)[:250]})
    except Exception:
        # Third-party spreadsheet parsers can raise XML, ZIP or cell decoding errors.
        errors.append({"error": "Unreadable CSV or XLSX file"})
    if not errors:
        try:
            signature, cutoff, expected = prepare(rows)
            with db.connect() as conn:
                repeated = duplicate(conn, rows, signature)
            if not repeated and name is not None:
                uid, _, _ = accept(db, rows, name, synthetic, signature, cutoff, expected)
        except DuplicateSnapshot:
            repeated = True
        except sa.exc.IntegrityError as exc:
            if getattr(exc.orig, "pgcode", None) == "23505":
                repeated = True
            else:
                errors.append({"error": "Database constraint violation"})
        except (ValueError, ArithmeticError) as exc:
            errors.append({"error": str(exc)[:250]})
    if repeated:
        errors.append({"error": "Dataset already exists"})
    if name is not None and errors:
        with db.begin() as conn:
            conn.execute(runs.insert().values(run_id=uuid4(), digest=signature,
                         status="duplicate" if repeated else "rejected",
                         summary={"errors": len(errors)}))
        raise HTTPException(409 if repeated else 422, errors)
    return UploadResult(valid=not errors, duplicate=repeated,
                        digest=signature if not errors or repeated else None,
                        tables=preview, errors=errors, dataset_id=uid)


@router.get("/datasets/schema")
def schema() -> dict[str, dict[str, str]]:
    return {name: {k: t.__name__ for k, t in fields.items()} for name, fields in COLUMNS.items()}


@router.post("/datasets/preview")
def preview(db: Database, files: list[UploadFile] = File(...), mapping: str = Form("{}")) -> UploadResult:
    return process(db, files, mapping)


@router.post("/datasets", status_code=201)
def upload(db: Database, files: list[UploadFile] = File(...), name: str = Form(..., max_length=100),
           synthetic: bool = Form(...), mapping: str = Form("{}")) -> UploadResult:
    if not name.strip() or any(ord(c) < 32 for c in name):
        raise HTTPException(422, "A printable dataset name is required")
    return process(db, files, mapping, name=name.strip(), synthetic=synthetic)


@router.get("/datasets")
def catalog(db: Database, page: Paging) -> Page:
    with db.connect() as conn:
        return page.query(conn, sa.select(datasets).order_by(datasets.c.created_at.desc(), datasets.c.dataset_id))


@router.get("/imports")
def history(db: Database, page: Paging) -> Page:
    with db.connect() as conn:
        return page.query(conn, sa.select(runs).order_by(runs.c.created_at.desc(), runs.c.run_id))


def lookup(conn, uid):
    return conn.execute(sa.select(datasets).where(datasets.c.dataset_id == uid)).mappings().one()


@router.get("/datasets/{dataset_id}")
def detail(dataset_id: UUID, db: Database) -> dict[str, Any]:
    with db.connect() as conn:
        record = lookup(conn, dataset_id)
        counts = conn.scalar(sa.select(runs.c.summary).where(runs.c.dataset_id == dataset_id))
        orders = TABLE_MAP["orders"]
        bounds = conn.execute(sa.select(sa.func.min(orders.c.ordered_at), sa.func.max(orders.c.ordered_at))
                              .where(orders.c.dataset_id == dataset_id)).one()
        return dict(record, counts=counts, first_order=bounds[0], last_order=bounds[1])


@router.get("/datasets/{dataset_id}/tables/{table}")
def records(dataset_id: UUID, table: str, db: Database, page: Paging) -> Page:
    if table not in TABLE_MAP:
        raise HTTPException(404, "Unknown table")
    with db.connect() as conn:
        lookup(conn, dataset_id)
        return page.query(conn, select_rows(TABLE_MAP[table], dataset_id))


@router.get("/datasets/{dataset_id}/export")
def export(dataset_id: UUID, db: Database, table: str | None = None) -> Response:
    """Supply a table for CSV or omit it for a complete XLSX workbook."""
    with db.connect() as conn:
        record = lookup(conn, dataset_id)
        prefix = "synthetic" if record["synthetic"] else "uploaded"
        if table is None:
            content = workbook_bytes(conn, dataset_id)
            filename = f"{prefix}-{dataset_id}.xlsx"
            mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        else:
            if table not in TABLE_MAP:
                raise HTTPException(404, "Unknown table")
            content = csv_bytes(conn, dataset_id, TABLE_MAP[table])
            filename = f"{table}.csv"
            mime = "text/csv"
    return Response(content, media_type=mime, headers={
        "Content-Disposition": f'attachment; filename="{filename}"',
        "X-Dataset-Origin": prefix})


@router.delete("/datasets/{dataset_id}", status_code=204)
def delete(dataset_id: UUID, db: Database, confirm_digest: str) -> Response:
    """Delete only the named snapshot when its current digest is confirmed."""
    with db.begin() as conn:
        record = lookup(conn, dataset_id)
        if confirm_digest != record["digest"]:
            raise HTTPException(409, "Confirm the dataset digest before deleting")
        conn.execute(datasets.delete().where(datasets.c.dataset_id == dataset_id))
    return Response(status_code=204)
