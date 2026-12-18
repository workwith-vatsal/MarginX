from dataclasses import asdict
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.analytics.engine import Analysis, Filters, Snapshot
from app.analytics.leakage import leakage
from app.analytics.scenarios import Comparison, simulate
from .common import Database, Page, Paging

router = APIRouter(prefix="/datasets/{dataset_id}", tags=["Analytics"])


class Result(BaseModel):
    dataset: dict[str, Any]
    filters: dict[str, Any]
    currency: Literal["INR"] = "INR"
    definitions: str = "002"
    data: dict[str, Any] | Page


class Metrics(BaseModel):
    orders: int
    delivered: int
    units: int
    units_returned: int
    returned: int
    failed: int
    cancelled: int
    cod_attempts: int
    failed_cod: int
    discounted_orders: int
    gross: Decimal
    discounts: Decimal
    refunds: Decimal
    net: Decimal
    recovered: Decimal
    cogs: Decimal
    gross_profit: Decimal
    freight: Decimal
    fulfilment: Decimal
    fees: Decimal
    contribution: Decimal
    failed_cod_cost: Decimal
    discounted_net: Decimal
    discount_rate: Decimal | None
    discount_dependency: Decimal | None
    return_rate: Decimal | None
    cod_failure_rate: Decimal | None
    delivery_failure_rate: Decimal | None
    margin: Decimal | None
    aov: Decimal | None


class Overview(Result):
    data: Metrics


def result(scope, data):
    return Result(dataset=scope.metadata, filters=asdict(scope.filters), data=data)


def load_snapshot(dataset_id: UUID, db: Database):
    with db.connect() as conn:
        try:
            return Snapshot(conn, dataset_id)
        except ValueError as exc:
            raise HTTPException(409, "Dataset failed financial completeness checks") from exc


def analyze(snapshot: Annotated[Snapshot, Depends(load_snapshot)], start: date | None = None, end: date | None = None,
            product_id: int | None = Query(None, gt=0), category: str | None = None,
            state: str | None = None, city: str | None = None,
            status: Literal["delivered", "returned", "failed", "cancelled"] | None = None,
            method: Literal["cod", "prepaid"] | None = None):
    if start and end and start > end:
        raise HTTPException(422, "Start date must precede or equal end date")
    filters = Filters(start, end, product_id, category, state, city, status, method)
    return snapshot.select(filters)


Scope = Annotated[Analysis, Depends(analyze)]


@router.get("/overview")
def overview(scope: Scope) -> Overview:
    return Overview(dataset=scope.metadata, filters=asdict(scope.filters), data=scope.summary())


@router.get("/sales")
def sales(scope: Scope, page: Paging, interval: Literal["month", "quarter"] = "month") -> Result:
    return result(scope, page.slice(scope.trend(interval)))


@router.get("/products")
def products(scope: Scope, page: Paging, level: Literal["product", "category"] = "product") -> Result:
    return result(scope, page.slice(scope.performance(level)))


@router.get("/regions")
def regions(scope: Scope, page: Paging, level: Literal["state", "city"] = "state") -> Result:
    return result(scope, page.slice(scope.performance(level)))


@router.get("/breakdown/{dimension}")
def breakdown(scope: Scope, page: Paging, dimension: Literal[
        "method", "promotion", "status", "reason", "segment", "buyer_type"]) -> Result:
    return result(scope, page.slice(scope.breakdown(dimension)))


@router.get("/customers")
def customers(scope: Scope, page: Paging, lifetime_windows: int = Query(1, ge=1, le=100)) -> Result:
    metrics = scope.customers(lifetime_windows)
    metrics["customers"] = page.slice(metrics["customers"])
    return result(scope, metrics)


@router.get("/cohorts")
def cohorts(scope: Scope, page: Paging) -> Result:
    return result(scope, page.slice(scope.cohorts()))


@router.get("/leakage")
def diagnostics(scope: Scope) -> Result:
    """Attribute observed costs and report separate non-additive comparisons."""
    return result(scope, leakage(scope))


@router.get("/scenarios")
def assumptions(scope: Scope) -> Result:
    """Return baseline controls and availability for this filtered scope."""
    return result(scope, simulate(scope))


@router.post("/scenarios")
def compare(scope: Scope, body: Comparison) -> Result:
    """Return read-only estimates for up to four policies using the same baseline."""
    try:
        return result(scope, simulate(scope, body.scenarios))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
