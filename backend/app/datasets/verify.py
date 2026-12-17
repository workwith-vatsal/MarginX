"""Read back every persisted field and CSV cell against a fresh seeded run."""
import csv
import os
from pathlib import Path

import sqlalchemy as sa

from app.db.schema_v1 import datasets
from .load import canonical, digest
from .reconcile import reference
from .sample import generate
from .validate import require, validate


def main():
    source = generate()
    signature = digest(source)
    folder = Path(__file__).resolve().parents[3] / "data" / "synthetic-2025" / signature
    actual = {}
    with sa.create_engine(os.environ["DATABASE_URL"]).connect() as conn:
        uid = conn.execute(sa.select(datasets.c.dataset_id).where(
            datasets.c.digest == signature, datasets.c.synthetic.is_(True))).scalar_one()
        for table, expected in canonical(source):
            fields = [c for c in table.c if c.name != "dataset_id"]
            query = sa.select(*fields).where(table.c.dataset_id == uid).order_by(*table.primary_key)
            records = [dict(row) for row in conn.execute(query).mappings()]
            require(records == expected, table.name, "database differs from generator")
            actual[table.name] = records
            with (folder / f"{table.name}.csv").open(encoding="utf8", newline="") as stream:
                reader = csv.DictReader(stream)
                require(reader.fieldnames == [c.name for c in fields], table.name, "CSV columns")
                for i, row in enumerate(expected, 1):
                    require(next(reader, None) == {k: str(v) for k, v in row.items()},
                            table.name, f"CSV mismatch at record {i}")
                require(next(reader, None) is None, table.name, "unexpected extra row")
            print(table.name, len(records))
    print(reference(validate(actual)))
    print("Verified PostgreSQL and CSV", signature)


if __name__ == "__main__":
    main()
