"""Expense attribution and non-additive management comparisons for one scope."""
from decimal import Decimal as D, ROUND_HALF_UP

from .metrics import ratio


def money(value):
    return D(value).quantize(D("0.01"), rounding=ROUND_HALF_UP)


def leakage(scope):
    baseline = scope.summary()
    lines = scope.lines
    issues = []
    observed_ids = set()

    def add(code, name, kind, frame, amount, evidence, cause, action, groups=None):
        ids = set(frame.order_id)
        impact = money(amount) if amount is not None else None
        if kind == "observed":
            observed_ids.update(ids)
        share = ratio(impact, baseline["net"], 100) if impact is not None else None
        severity = ("Unavailable" if impact is None else "Clear" if not impact else
                    "High" if share is None or share >= 1 else "Medium" if share >= D(".25") else "Low")
        issues.append(dict(code=code, name=name, kind=kind, impact=impact, orders=len(ids),
                           severity=severity, evidence=evidence, cause=cause, action=action,
                           products=frame["product"].value_counts().index.tolist()[:5],
                           regions=frame.state.value_counts().index.tolist()[:5],
                           groups=groups or []))

    # Every expense component has only one owner. Refund principal is already in net sales.
    returned = lines[lines.units_returned > 0]
    original = sum(returned.units_returned * returned.unit_cost, D(0))
    impaired = returned[returned.units_returned * returned.unit_cost > returned.recovered]
    add("returns", "Product returns", "observed", impaired, original - baseline["recovered"],
        f"{baseline['units_returned']} returned units. Original cost ₹{original:,.2f} less "
        f"₹{baseline['recovered']:,.2f} recovered. Only orders with unrecovered cost are flagged.",
        "Some returned inventory may need repair or disposal.",
        "Inspect return reasons by SKU and check how recovered goods are graded.")

    failed = lines[lines.cod_attempt & (lines.status == "failed")]
    add("cod", "Failed COD deliveries", "observed", failed, baseline["failed_cod_cost"],
        f"{baseline['failed_cod']} of {baseline['cod_attempts']} COD attempts failed. "
        "Includes allocated outbound and reverse costs, fulfilment and fees.",
        "Failed handovers may reflect address errors or payment refusal.",
        "Test address and order confirmation in the affected locations before dispatch.")

    delivered = lines[lines.delivered]
    costs = delivered.groupby("order_id")[["freight", "fulfilment", "fees", "gross", "discounts"]].sum()
    for code, label, field, target, rule, cause, action in (
        ("shipping", "Shipping overruns", "freight", D(100), "₹100 per delivered order",
         "Remote routes or reverse freight may be pushing up charges.",
         "Compare carrier invoices by zone and split out reverse freight."),
        ("fulfilment", "Fulfilment overruns", "fulfilment", D(24), "₹24 per delivered order",
         "Returned parcels can require extra handling.",
         "Review repacking time and handling charges on the affected orders."),
        ("fees", "Payment processing fees", "fees",
         (costs.gross - costs.discounts) * D(".02"), "2% of discounted merchandise before refunds",
         "Flat collection fees may weigh more heavily on small baskets.",
         "Compare effective fees by payment method and basket size before negotiating rates."),
    ):
        excess = costs[field] - target
        above = excess[excess > 0]
        affected = delivered[delivered.order_id.isin(above.index)]
        add(code, label, "observed", affected, sum(above, D(0)),
            f"Only paid costs above the review threshold of {rule}. "
            f"Total {field} on flagged orders ₹{sum(affected[field], D(0)):,.2f}.",
            cause, action)

    # Only the retained share of a promotion can generate an incremental sale.
    deep = delivered[(delivered.discounts > delivered.gross * D(".15")) &
                     (delivered.units > delivered.units_returned)]
    opportunity = sum(((r.discounts - r.gross * D(".15")) * (r.units - r.units_returned)
                       / r.units for r in deep.itertuples()), D(0))
    add("discounts", "Deep discounts", "estimate", deep, opportunity,
        "Discount above 15% of list value on retained units. Assumes unchanged demand, costs and returns.",
        "Promotions may be applied to purchases that would occur at a higher price.",
        "Test a 15% cap with a control group and measure contribution per visitor.")

    cancelled = lines[lines.status == "cancelled"]
    average = ratio(sum(delivered.contribution, D(0)), baseline["delivered"])
    potential = (None if average is None else max(D(0), average) * baseline["cancelled"])
    add("cancellations", "Pre-dispatch cancellations", "estimate", cancelled, potential,
        "Cancelled orders × positive average delivered contribution. Assumes all would convert at "
        "the same mix. No booked sale or incurred expense is attributed here.",
        "Stock availability or delivery promises may cause cancellations.",
        "Capture cancellation reasons and test earlier stock confirmation.")

    for code, name, field, target, cause, action in (
        ("products", "Low-margin products", "product_id", D(10),
         "High unit costs, markdowns or returns may compress product margins.",
         "Review supplier terms and price floors for flagged products."),
        ("regions", "Regional margin gaps", "state", baseline["margin"],
         "Route cost, COD exposure and product mix may vary by state.",
         "Compare similar baskets and payment methods across states."),
        ("segments", "Unprofitable customer segments", "segment", D(0),
         "Failed deliveries or repeated returns may concentrate in a segment.",
         "Check first-order failure rates and contribution before increasing acquisition spend."),
    ):
        details = []
        if target is not None:
            for key, frame in lines.groupby(field, observed=True):
                net = sum(frame.net, D(0))
                profit = sum(frame.contribution, D(0))
                gap = money(net * target / 100 - profit)
                if gap <= 0:
                    continue
                title = str(key) if field != "product_id" else frame["product"].iloc[0]
                details.append(dict(key=str(key), label=title, net=net, contribution=profit,
                                    margin=ratio(profit, net, 100), gap=gap))
        details.sort(key=lambda r: r["gap"], reverse=True)
        match = {r["key"] for r in details}
        affected = lines[lines[field].astype(str).isin(match)]
        benchmark = "unavailable" if target is None else f"{target:.2f}%"
        add(code, name, "comparison", affected,
            None if target is None else sum((d["gap"] for d in details), D(0)),
            f"Contribution shortfall against {benchmark} of net sales by group. "
            "Losses on zero-sales groups are included. This comparison overlaps other findings.",
            cause, action, details)

    issues.sort(key=lambda issue: issue["impact"] or D(0), reverse=True)
    observed = sum((i["impact"] for i in issues if i["kind"] == "observed"), D(0))
    return dict(baseline=baseline, observed=observed, observed_orders=len(observed_ids), issues=issues)
