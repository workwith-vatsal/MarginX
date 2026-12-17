"""Reference arithmetic for dataset acceptance. Input must pass validate()."""
from decimal import Decimal as D


def allocate(amount, items):
    """Return shares keyed by line number using integer paise and largest remainders."""
    weights = {r["line_no"]: int(r["unit_price"] * 100) * r["quantity"] for r in items}
    if not sum(weights.values()):
        weights = {r["line_no"]: r["quantity"] for r in items}
    total = sum(weights.values())
    cents = int(amount * 100)
    shares = {k: divmod(cents * w, total) for k, w in weights.items()}
    remaining = cents - sum(q for q, _ in shares.values())
    bonus = set(sorted(shares, key=lambda k: (-shares[k][1], k))[:remaining])
    return {k: D(q + int(k in bonus)) / 100 for k, (q, _) in shares.items()}


def reference(groups):
    gross = discounts = refunds = cost = freight = fulfilment = fees = D(0)
    delivered = returned = attempts = failures = 0
    for group in groups.values():
        order = group["orders"][0]
        status = order["status"]
        if status in ("returned", "delivered"):
            delivered += 1
            returned += status == "returned"
            for row in group["order_items"]:
                gross += row["unit_price"] * row["quantity"]
                cost += row["unit_cost"] * row["quantity"]
            discounts += sum(r["amount"] for r in group["discounts"])
            refunds += sum(r["amount"] for r in group["refund_lines"])
            cost -= sum(r["recovered"] for r in group["returns"])
        if order["method"] == "cod" and status != "cancelled":
            attempts += 1
            failures += status == "failed"
        freight += sum(r["freight"] for r in group["shipments"])
        fulfilment += sum(r["fulfilment"] for r in group["shipments"])
        fees += sum(r["fee"] for r in group["payments"])
    net = gross - discounts - refunds
    profit = net - cost - freight - fulfilment - fees
    return dict(orders=len(groups), gross=gross, discounts=discounts, refunds=refunds,
                net=net, cogs=cost, gross_profit=net-cost, freight=freight,
                fulfilment=fulfilment, fees=fees, contribution=profit,
                margin=profit * 100 / net if net else None,
                aov=net / delivered if delivered else None,
                return_rate=D(returned * 100) / delivered if delivered else None,
                cod_failure_rate=D(failures * 100) / attempts if attempts else None)
