"""The public site has its own router and never mounts the admin dataset router."""
from threading import Lock
from typing import Literal
from uuid import UUID

import sqlalchemy as sa
from fastapi import Depends, FastAPI, HTTPException

from app.api import analytics, reports
from app.api.common import Database, Paging
from app.api.datasets import detail, records
from app.db.schema_v1 import datasets

SAMPLE = "dfe8528372be36359da67d11d502426519f28a8383580e698e1c256abee2b014"
ROOT = "/api/v1/datasets"
PUBLIC_SAMPLE = sa.select(datasets).where(
    datasets.c.digest == SAMPLE, datasets.c.synthetic.is_(True),
    datasets.c.seed == 42, datasets.c.generator_version == "1.0",
)


def require_sample(dataset_id: UUID, db: Database):
    with db.connect() as conn:
        if conn.scalar(PUBLIC_SAMPLE.where(datasets.c.dataset_id == dataset_id)) is None:
            raise HTTPException(404, "Demo dataset unavailable")


def demo_app():
    demo = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)

    @demo.get(ROOT)
    def catalog(db: Database, page: Paging):
        with db.connect() as conn:
            return page.query(conn, PUBLIC_SAMPLE)

    guard = [Depends(require_sample)]
    # Bound database transfer on the free plan. Only the immutable, approved
    # sample is cached. Snapshot.select makes a separate frame per request.
    lock = Lock()
    cached = None

    def sample_snapshot(dataset_id: UUID, db: Database, allowed=Depends(require_sample)):
        nonlocal cached
        with lock:
            if cached is None or cached.metadata["dataset_id"] != dataset_id:
                cached = analytics.load_snapshot(dataset_id, db)
            return cached

    demo.dependency_overrides[analytics.load_snapshot] = sample_snapshot
    demo.add_api_route(ROOT + "/{dataset_id}", detail, methods=["GET"], dependencies=guard)

    @demo.get(ROOT + "/{dataset_id}/tables/{table}", dependencies=guard)
    def choices(dataset_id: UUID, table: Literal["products", "locations"], db: Database, page: Paging):
        return records(dataset_id, table, db, page)

    # The only POST computes hypothetical totals in memory.
    for router in (analytics.router, reports.router):
        demo.include_router(router, prefix="/api/v1", dependencies=guard)
    return demo
