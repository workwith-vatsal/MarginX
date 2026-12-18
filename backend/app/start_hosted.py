"""Start one private web service against a dedicated PostgreSQL database."""
import os

import sqlalchemy as sa
import uvicorn
from alembic import command
from alembic.config import Config

from app.datasets.load import load
from app.datasets.sample import generate
from app.db.schema_v1 import datasets
from app.admin import DDL
from app.hosted import create_app


def prepare_database():
    url = sa.engine.make_url(os.environ["DATABASE_URL"])
    if url.get_backend_name() != "postgresql" or url.query.get("sslmode") not in (
        "require", "verify-ca", "verify-full"
    ):
        raise RuntimeError("Supply a dedicated PostgreSQL URL with sslmode=require or stronger")
    command.upgrade(Config("alembic.ini"), "head")
    engine = sa.create_engine(url, hide_parameters=True)
    try:
        with engine.begin() as conn:
            conn.execute(sa.text(DDL))
            empty = conn.scalar(sa.select(datasets.c.dataset_id).limit(1)) is None
        if empty:
            load(engine, generate())
    finally:
        engine.dispose()


if __name__ == "__main__":
    site = create_app()
    prepare_database()
    uvicorn.run(site, host="0.0.0.0", port=int(os.getenv("PORT", "10000")), access_log=False)
