"""Reusable, read-only snapshot analytics. No HTTP or database credentials here."""
from dataclasses import dataclass
from datetime import date
from numbers import Integral
from uuid import UUID

import pandas as pd
from sqlalchemy import text

from .customers import customer_metrics, retention
from .metrics import ratio, summarize

QUERY = text("""
    SELECT f.*, p.name AS product, p.sku, p.category, l.city, l.state,
           i.unit_cost
    FROM line_facts f
    LEFT JOIN order_items i USING (dataset_id,order_id,line_no,product_id)
    LEFT JOIN products p USING (dataset_id,product_id)
    JOIN locations l USING (dataset_id,location_id)
    WHERE f.dataset_id = :uid
    ORDER BY f.ordered_at,f.order_id,f.line_no
""")

DIMENSIONS = {
    "product": ["product_id", "sku", "product"],
    "category": ["category"], "state": ["state"], "city": ["state", "city"],
    "status": ["status"], "method": ["method"], "promotion": ["promotion"],
    "reason": ["reason"], "segment": ["segment"], "buyer_type": ["buyer_type"],
}


@dataclass(frozen=True)
class Filters:
    start: date | None = None
    end: date | None = None
    product_id: int | None = None
    category: str | None = None
    state: str | None = None
    city: str | None = None
    status: str | None = None
    method: str | None = None

    def __post_init__(self):
        if self.start and self.end and self.start > self.end:
            raise ValueError("Start date must precede or equal end date")
        if self.status is not None and self.status not in {"cancelled", "failed", "returned", "delivered"}:
            raise ValueError("Unknown order status")
        if self.method is not None and self.method not in {"cod", "prepaid"}:
            raise ValueError("Unknown payment method")


class Snapshot:
    def __init__(self, connection, dataset_id):
        uid = UUID(str(dataset_id))
        self.metadata = dict(connection.execute(text(
            "SELECT * FROM datasets WHERE dataset_id=:uid"), {"uid": uid}).mappings().one())
        data = pd.read_sql(QUERY, connection, params={"uid": uid}, coerce_float=False)
        if data.empty or not data.complete.all() or data.contribution.isna().any():
            raise ValueError("Incomplete financial records in snapshot")
        purchases = data[data.delivered].drop_duplicates("order_id")
        first = purchases.drop_duplicates("customer_id").set_index("customer_id")
        data["first_day"] = data.customer_id.map(first.day)
        data["buyer_type"] = "no sale"
        data.loc[data.delivered, "buyer_type"] = "returning"
        data.loc[data.order_id.isin(first.order_id), "buyer_type"] = "new"
        data["promotion"] = data.promotion.fillna("No promotion")
        data["reason"] = data.reason.fillna("No return")
        self._data = data
        self.metadata["last_order_day"] = data.day.max()

    def select(self, filters=Filters()):
        data = self._data
        mask = data.complete.copy()
        if filters.start:
            mask &= data.day >= filters.start
        if filters.end:
            mask &= data.day <= filters.end
        for column in ("product_id", "category", "state", "city", "status", "method"):
            value = getattr(filters, column)
            if value is not None:
                mask &= data[column] == value
        return Analysis(data.loc[mask].copy(), self.metadata, filters)


class Analysis:
    def __init__(self, lines, metadata, filters):
        self.lines = lines
        self.metadata = metadata
        self.filters = filters
        frequency = lines[lines.delivered].groupby("customer_id").order_id.nunique()
        visits = lines.customer_id.map(frequency).fillna(0)
        lines["segment"] = pd.cut(visits, [-1, 0, 1, 3, float("inf")],
                                  labels=["no purchase", "single", "repeat", "frequent"])

    def summary(self):
        return summarize(self.lines)

    def breakdown(self, dimension):
        keys = DIMENSIONS[dimension]
        result = []
        for label, group in self.lines.groupby(keys, observed=True, sort=True):
            labels = {key: int(value) if isinstance(value, Integral) else value
                      for key, value in zip(keys, label)}
            result.append(labels | summarize(group))
        return result

    def performance(self, dimension="product"):
        if dimension not in ("product", "category", "city", "state"):
            raise ValueError("Expected product, category, city or state")
        rows = self.breakdown(dimension)
        if not rows:
            return []
        benchmark = self.summary()["margin"]
        threshold = sorted(r["net"] for r in rows)[(3 * len(rows)) // 4]
        for row in rows:
            row["high_sales_low_margin"] = (
                row["net"] >= threshold and row["margin"] is not None
                and benchmark is not None and row["margin"] < benchmark)
        return sorted(rows, key=lambda r: r["contribution"], reverse=True)

    def trend(self, interval="month"):
        freq = {"month": "M", "quarter": "Q"}[interval]
        periods = pd.to_datetime(self.lines.day).dt.to_period(freq)
        result = []
        previous = None
        for period, frame in self.lines.groupby(periods):
            row = dict(period=str(period), **summarize(frame))
            prior = result[-1] if previous is not None and period == previous + 1 else None
            row["sales_growth"] = ratio(row["net"] - prior["net"], prior["net"], 100) if prior else None
            row["contribution_change"] = row["contribution"] - prior["contribution"] if prior else None
            result.append(row)
            previous = period
        return result

    def customers(self, lifetime_windows=1):
        return customer_metrics(self.lines, lifetime_windows)

    def cohorts(self):
        return retention(self.lines, self.filters, self.metadata["last_order_day"])
