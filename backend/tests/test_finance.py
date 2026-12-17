from decimal import Decimal as D

from app.datasets.reconcile import allocate, reference
from app.datasets.sample import generate
from app.datasets.validate import validate


def order(status, price, cost, discount, refund, recovery, freight):
    return dict(orders=[dict(method="cod", status=status)],
                order_items=[dict(unit_price=D(price), unit_cost=D(cost), quantity=1)],
                discounts=[dict(amount=D(discount))], refund_lines=[dict(amount=D(refund))],
                returns=[dict(recovered=D(recovery))], payments=[],
                shipments=[dict(freight=D(freight), fulfilment=D(0))])


def test_independent_four_order_example():
    groups = {
        1: order("delivered", 1000, 500, 100, 0, 0, 60),
        2: order("returned", 500, 250, 50, 450, 200, 90),
        3: order("failed", 800, 300, 0, 0, 0, 70),
        4: order("cancelled", 400, 200, 0, 0, 0, 0),
    }
    assert reference(groups) == dict(
        orders=4, gross=1500, discounts=150, refunds=450, net=900, cogs=550,
        gross_profit=350, freight=220, fulfilment=0, fees=0, contribution=130,
        margin=D(13000)/900, aov=450, return_rate=50, cod_failure_rate=D(100)/3)


def test_no_sales():
    result = reference({1: order("cancelled", 400, 200, 0, 0, 0, 0)})
    assert all(result[k] is None for k in ("margin", "cod_failure_rate", "return_rate", "aov"))
    assert result["contribution"] == 0


def test_partial_return_and_two_lines():
    row = order("returned", 500, 200, 100, 450, 160, 50)
    row["order_items"][0]["quantity"] = 2
    row["order_items"].append(dict(unit_price=D(300), unit_cost=D(100), quantity=1))
    row["payments"] = [dict(fee=D("8.50")), dict(fee=D(0))]
    row["shipments"].append(dict(freight=D(40), fulfilment=D(15)))
    result = reference({1: row})
    assert result["net"] == 750 and result["cogs"] == 340
    assert result["contribution"] == D("296.50")
    assert result["return_rate"] == 100


def test_paise_allocation():
    items = [dict(line_no=i, unit_price=D(100), quantity=1) for i in (2, 1, 3)]
    assert allocate(D(".02"), items) == {1: D(".01"), 2: D(".01"), 3: 0}
    for item in items:
        item["unit_price"] = D(0)
    items[0]["quantity"] = 2
    assert allocate(D(4), items) == {1: 1, 2: 2, 3: 1}
    for group in validate(generate(100)).values():
        for movement in group["shipments"]:
            shares = allocate(movement["freight"], group["order_items"])
            assert sum(shares.values()) == movement["freight"]
