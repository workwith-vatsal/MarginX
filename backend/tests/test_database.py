import os
from uuid import uuid4

from alembic import command
from alembic.config import Config
import pytest
import sqlalchemy as sa

from app.datasets.load import load
from app.datasets.sample import generate
from app.db.schema_v1 import datasets, metadata, runs


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="requires dedicated PostgreSQL")
def test_migration_and_load(monkeypatch):
    url = sa.engine.make_url(os.environ["TEST_DATABASE_URL"])
    assert url.database == "marginx_test" and url.host == "127.0.0.1"
    assert url != sa.engine.make_url(os.environ["DATABASE_URL"])
    schema = "test_" + uuid4().hex
    admin = sa.create_engine(url)
    with admin.begin() as conn:
        conn.execute(sa.schema.CreateSchema(schema))
    scoped = url.update_query_dict({"options": "-csearch_path=" + schema})
    monkeypatch.setenv("DATABASE_URL", scoped.render_as_string(hide_password=False))
    engine = sa.create_engine(scoped)
    cfg = Config("alembic.ini")
    try:
        command.upgrade(cfg, "head")
        command.downgrade(cfg, "base")
        assert not set(metadata.tables).intersection(sa.inspect(engine).get_table_names())
        command.upgrade(cfg, "head")
        command.check(cfg)
        rows = generate(120)
        uid, _, counts = load(engine, rows)
        assert load(engine, rows)[0] == uid
        assert counts["orders"] == 120
        with engine.begin() as conn:
            assert conn.scalar(sa.select(sa.func.count()).select_from(runs)) == 1
            conn.exec_driver_sql("ALTER TABLE orders ADD CONSTRAINT inject_failure CHECK (order_id <= 120)")
        with pytest.raises(sa.exc.IntegrityError):
            load(engine, generate(121))
        with engine.connect() as conn:
            assert conn.scalar(sa.select(sa.func.count()).select_from(datasets)) == 1
            assert conn.exec_driver_sql("SELECT count(*) FROM orders").scalar() == 120
        with pytest.raises(sa.exc.IntegrityError), engine.begin() as conn:
            conn.exec_driver_sql("UPDATE orders SET customer_id = 999999")
        with pytest.raises(sa.exc.IntegrityError), engine.begin() as conn:
            conn.exec_driver_sql("UPDATE shipments SET freight = -1")
        command.downgrade(cfg, "base")
    finally:
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(sa.schema.DropSchema(schema, cascade=True))
