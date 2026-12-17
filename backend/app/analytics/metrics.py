"""Exact line-to-order aggregation for a single validated snapshot."""
from decimal import Decimal

MONEY = ("gross", "discounts", "refunds", "net", "recovered", "cogs", "gross_profit",
         "freight", "fulfilment", "fees", "contribution")


def ratio(value, base, scale=1):
    return Decimal(value) * scale / Decimal(base) if base else None


def summarize(lines):
    def count(mask):
        return lines.loc[mask, "order_id"].nunique()

    sales = lines.delivered
    failed = lines.status == "failed"
    cod = lines.cod_attempt
    returns = lines.units_returned > 0
    discounted = lines.discounts > 0
    totals = {key: sum(lines[key], Decimal(0)) for key in MONEY}
    delivered = count(sales)
    attempts = count(cod)
    discounts = count(discounted)
    returned = count(returns)
    failed_cod = count(failed & cod)
    failures = count(failed)
    return dict(
        **totals, orders=lines.order_id.nunique(), delivered=delivered,
        units=int(lines.units.sum()), units_returned=int(lines.units_returned.sum()),
        returned=returned, failed=failures, cancelled=count(lines.status == "cancelled"),
        cod_attempts=attempts, failed_cod=failed_cod,
        failed_cod_cost=-sum(lines.loc[failed & cod, "contribution"], Decimal(0)),
        discounted_orders=discounts, discounted_net=sum(lines.loc[discounted, "net"], Decimal(0)),
        discount_rate=ratio(totals["discounts"], totals["gross"], 100),
        discount_dependency=ratio(discounts, delivered, 100),
        return_rate=ratio(returned, delivered, 100),
        cod_failure_rate=ratio(failed_cod, attempts, 100),
        delivery_failure_rate=ratio(failures, delivered + failures, 100),
        margin=ratio(totals["contribution"], totals["net"], 100),
        aov=ratio(totals["net"], delivered),
    )
