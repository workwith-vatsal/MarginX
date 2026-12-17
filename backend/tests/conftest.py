"""PostgreSQL integration tests. Never migrate the development database here."""
import os
from uuid import uuid4

from alembic import command
from alembic.config import Config
import pytest
import sqlalchemy as sa

from app.analytics.engine import Snapshot
from app.analytics.verify import reconcile
from app.datasets.load import load
from app.datasets.sample import generate


@pytest.fixture(scope="session")
def database():
    if not os.getenv("TEST_DATABASE_URL"):
        pytest.skip("requires dedicated PostgreSQL")
    url = sa.engine.make_url(os.environ["TEST_DATABASE_URL"])
    assert url.database == "marginx_test" and url.host == "127.0.0.1"
    assert url != sa.engine.make_url(os.environ["DATABASE_URL"])
    schema = "analytics_" + uuid4().hex
    admin = sa.create_engine(url)
    with admin.begin() as conn:
        conn.execute(sa.schema.CreateSchema(schema))
    scoped = url.update_query_dict({"options": "-csearch_path=" + schema})
    engine = sa.create_engine(scoped)
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("DATABASE_URL", scoped.render_as_string(hide_password=False))
            command.upgrade(Config("alembic.ini"), "head")
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(sa.schema.DropSchema(schema, cascade=True))
        admin.dispose()


@pytest.fixture(scope="session")
def sample(database):
    rows = generate()
    uid, _, _ = load(database, rows)
    load(database, generate(20, seed=80), seed=80)  # same order IDs, different dataset
    with database.connect() as conn:
        report = reconcile(conn, rows)
        assert report.metadata["dataset_id"] == uid
        return Snapshot(conn, uid)
