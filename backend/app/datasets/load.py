"""Validate, fingerprint, load atomically and export a synthetic snapshot."""
import csv
import hashlib
import json
import os
from pathlib import Path
from uuid import uuid4

import sqlalchemy as sa

from app.db.schema_v1 import datasets, runs
from .sample import CUTOFF, TABLES, VERSION, generate
from .validate import validate


def canonical(rows):
    for table in TABLES:
        keys = [c.name for c in table.primary_key if c.name != "dataset_id"]
        yield table, sorted(rows[table.name], key=lambda row: tuple(row[k] for k in keys))


def digest(rows):
    result = hashlib.sha256()
    for table, records in canonical(rows):
        result.update(table.name.encode())
        for row in records:
            result.update(json.dumps(row, sort_keys=True, default=str).encode())
            result.update(b"\n")
    return result.hexdigest()


def load(engine, rows, seed=42):
    validate(rows)
    return persist(engine, rows, digest(rows), name="Synthetic India 2025", synthetic=True,
                   seed=seed, generator_version=VERSION, cutoff=CUTOFF)


class DuplicateSnapshot(ValueError):
    pass


def persist(engine, rows, signature, *, check=None, **details):
    """Write a validated snapshot. Optional reconciliation runs before commit."""
    counts = {name: len(records) for name, records in rows.items()}
    with engine.begin() as conn:
        existing = conn.scalar(sa.select(datasets.c.dataset_id).where(datasets.c.digest == signature))
        if existing and check:
            raise DuplicateSnapshot("Dataset already exists")
        uid = existing or uuid4()
        if existing is None:
            conn.execute(datasets.insert().values(
                dataset_id=uid, digest=signature, **details))
        for table in TABLES:
            records = rows[table.name]
            if not existing:
                for i in range(0, len(records), 1000):
                    conn.execute(table.insert(), [dict(r, dataset_id=uid) for r in records[i:i+1000]])
            actual = conn.scalar(sa.select(sa.func.count()).select_from(table)
                                 .where(table.c.dataset_id == uid))
            if actual != len(records):
                raise ValueError(f"{table.name}: count mismatch")
        if not existing:
            if check:
                check(conn, uid)
            conn.execute(runs.insert().values(run_id=uuid4(), dataset_id=uid,
                         digest=signature, status="accepted", summary=counts))
    return uid, signature, counts


def main():
    rows = generate()
    uid, signature, counts = load(sa.create_engine(os.environ["DATABASE_URL"]), rows)
    folder = Path(__file__).resolve().parents[3] / "data" / "synthetic-2025" / signature
    folder.mkdir(exist_ok=True, parents=True)
    for table, records in canonical(rows):
        with (folder / f"{table.name}.csv").open("w", newline="", encoding="utf8") as stream:
            writer = csv.DictWriter(stream, [c.name for c in table.c if c.name != "dataset_id"])
            writer.writeheader()
            writer.writerows(records)
    print(uid, signature, counts)


if __name__ == "__main__":
    main()
