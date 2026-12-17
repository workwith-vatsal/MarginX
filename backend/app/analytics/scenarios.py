"""Reweight observed order outcomes without modifying source records."""
from decimal import Decimal as D
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .leakage import money
from .metrics import ratio

Rate = Annotated[D, Field(ge=0, le=100, decimal_places=2)]
Adjustment = Annotated[D, Field(ge=-100, le=500, decimal_places=2)]
FIELDS = ("gross", "discounts", "refunds", "cogs", "freight", "fulfilment", "fees")


class Scenario(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=60)
    discount_rate: Rate | None = None
    return_rate: Rate | None = None
    cod_failure_rate: Rate | None = None
    shipping: D | None = Field(default=None, ge=0, le=100000000, decimal_places=2)
    cost_change: Adjustment = D(0)
    fee_change: Adjustment = D(0)


class Comparison(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenarios: list[Scenario] = Field(min_length=1, max_length=4)

    @field_validator("scenarios")
    @classmethod
    def distinct_names(cls, plans: list[Scenario]) -> list[Scenario]:
        if len({plan.name.lower() for plan in plans}) != len(plans):
            raise ValueError("Use a distinct name for each plan.")
        return plans


def profiles(lines):
    """A returned order includes all matching lines, even units the buyer kept."""
    returned_ids = lines.loc[lines.units_returned > 0, "order_id"]
    returned = lines.order_id.isin(returned_ids)
    failed = lines.cod_attempt & (lines.status == "failed")
    masks = {"kept": lines.delivered & ~returned, "returned": returned, "failed": failed,
             "fixed": ~lines.delivered & ~failed}
    return {key: {k: sum(lines.loc[mask, k], D(0)) for k in FIELDS} for key, mask in masks.items()}


def simulate(scope, scenarios=()):
    b = scope.summary()
    attempts = b["delivered"] + b["failed"]
    inputs = {k: None if b[k] is None else money(b[k])
              for k in ("discount_rate", "return_rate", "cod_failure_rate")}
    inputs.update(shipping=money(b["freight"]/attempts) if attempts else None,
                  cost_change=D(0), fee_change=D(0))
    enabled = dict(discount_rate=b["gross"] > b["discounts"], shipping=attempts > 0,
                   cost_change=b["cogs"] > 0, fee_change=b["fees"] > 0,
                   return_rate=0 < b["returned"] < b["delivered"] and not scope.filters.status,
                   cod_failure_rate=0 < b["failed_cod"] < b["cod_attempts"] and not scope.filters.status)
    results = []
    if scenarios:
        groups = profiles(scope.lines)
        for scenario in scenarios:
            changes = {key: value for key, value in scenario.model_dump(exclude={"name"}).items()
                       if value is not None and value != inputs[key]}
            unsupported = [key for key in changes if not enabled[key]]
            if unsupported:
                raise ValueError("Insufficient observations for " + ", ".join(unsupported))
            results.append(project(b, groups, changes, scenario.name))
    return dict(baseline=b, inputs=inputs, enabled=enabled, estimates=results)


def project(b, groups, changes, name):
    failed = D(b["failed_cod"])
    delivered = D(b["delivered"])
    returned = D(b["returned"])
    if "cod_failure_rate" in changes:
        failed = changes["cod_failure_rate"] * b["cod_attempts"] / 100
        delivered += b["failed_cod"] - failed
        returned = returned * delivered / b["delivered"]
    if "return_rate" in changes:
        returned = delivered * changes["return_rate"] / 100
    factors = {
        "fixed": D(1),
        "failed": ratio(failed, b["failed_cod"]) or D(0),
        "returned": ratio(returned, b["returned"]) or D(0),
        "kept": ratio(delivered - returned, b["delivered"] - b["returned"]) or D(0),
    }
    modeled = {field: sum(group[field] * factors[key] for key, group in groups.items())
               for field in FIELDS}
    if "discount_rate" in changes:
        paid = modeled["gross"] - modeled["discounts"]
        modeled["discounts"] = modeled["gross"] * changes["discount_rate"] / 100
        if not paid and modeled["gross"]:
            raise ValueError("Discount projection needs positive paid merchandise")
        if paid:
            modeled["refunds"] *= (modeled["gross"] - modeled["discounts"]) / paid
    if "shipping" in changes:
        modeled["freight"] = changes["shipping"] * (b["delivered"] + b["failed"])
    modeled["fees"] *= 1 + changes.get("fee_change", D(0)) / 100
    modeled["cogs"] *= 1 + changes.get("cost_change", D(0)) / 100
    amounts = {k: money(v) for k, v in modeled.items()}
    net = amounts["gross"] - amounts["discounts"] - amounts["refunds"]
    gross_profit = net - amounts["cogs"]
    profit = gross_profit - amounts["freight"] - amounts["fulfilment"] - amounts["fees"]
    delta = profit - b["contribution"]
    return dict(name=name, changes=changes, **amounts, net=net, gross_profit=gross_profit,
                contribution=profit, margin=ratio(profit, net, 100), delta=delta,
                change_pct=ratio(delta, abs(b["contribution"]), 100),
                delivered=delivered, returned=returned, failed_cod=failed)
