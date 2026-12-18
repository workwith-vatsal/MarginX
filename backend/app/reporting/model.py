"""One immutable analytical scope supplies every management format."""
from dataclasses import asdict

from app.analytics.leakage import leakage
from app.datasets.sample import IST

METHODS = [
    "INR excluding GST, attributed to the original order date in Asia/Kolkata.",
    "Net sales deduct discounts and recognised refunds once. Failed and cancelled orders earn no sales.",
    "COGS deducts recovered inventory. Contribution deducts freight, fulfilment and processing fees.",
    "Rates use distinct eligible orders. Blank values indicate an unavailable denominator.",
    "Return cost covers unrecovered inventory. Failed COD costs include both delivery directions.",
    "Delivered-order review thresholds are INR 100 freight, INR 24 handling and 2% of pre-refund paid value.",
    "Flagged costs already reduce contribution. Estimates and margin gaps can overlap and must not be added.",
    "Repeat buyers made at least two delivered purchases in scope. LTV uses one window of buyer contribution.",
]


def provenance(scope):
    meta = scope.metadata
    filters = {k: str(v) for k, v in asdict(scope.filters).items() if v is not None}
    return dict(dataset_id=str(meta["dataset_id"]), dataset=meta["name"],
                origin="Synthetic" if meta["synthetic"] else "Uploaded",
                digest=meta["digest"], cutoff=meta["cutoff"].astimezone(IST).isoformat(),
                first_day=str(scope.lines.day.min()), last_day=str(scope.lines.day.max()),
                filters=" | ".join(f"{k}={v}" for k, v in filters.items()) or "All orders",
                currency="INR", definitions="002")


def management(scope):
    report = leakage(scope)
    customers = scope.customers()
    customers.pop("customers")
    return dict(**report, source=provenance(scope), products=scope.performance("product"),
                regions=scope.performance("state"), months=scope.trend(), customers=customers,
                segments=scope.breakdown("segment"), methods=METHODS)


def tables(report):
    """Flat sections suitable for Excel worksheets and a tidy management CSV."""
    yield "Overview", [{"metric": k, "value": v} for k, v in {
        **report["baseline"], "observed": report["observed"],
        "observed_orders": report["observed_orders"]}.items()]
    for name in ("months", "products", "regions", "segments"):
        yield name.title(), report[name]
    yield "Customers", [{"metric": k, "value": v} for k, v in report["customers"].items()]
    yield "Findings", [{k: ", ".join(v) if isinstance(v, list) else v
                        for k, v in row.items() if k != "groups"} for row in report["issues"]]
    yield "Scope", [{"field": k, "value": v} for k, v in report["source"].items()]
    yield "Method", [{"assumption": row} for row in report["methods"]]
