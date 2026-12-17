"""Window-level purchase frequency, contribution and observed cohort retention."""
from decimal import Decimal

import numpy as np
import pandas as pd

from .metrics import ratio


def customer_metrics(lines, lifetime_windows):
    if type(lifetime_windows) is not int or lifetime_windows < 1:
        raise ValueError("Expected a positive integer number of windows")
    buyers = lines[lines.delivered].groupby("customer_id").order_id.nunique()
    customers = lines.groupby("customer_id").agg(
        net=("net", "sum"), contribution=("contribution", "sum"), segment=("segment", "first"))
    customers["purchases"] = buyers.reindex(customers.index, fill_value=0)
    count = len(buyers)
    repeats = int(np.count_nonzero(buyers.to_numpy() > 1))
    profit = sum(customers.loc[buyers.index, "contribution"], Decimal(0))
    return dict(
        buyers=count, repeat_buyers=repeats, repeat_rate=ratio(repeats, count, 100),
        new_buyers=lines.loc[lines.buyer_type == "new", "customer_id"].nunique(),
        average_spend=ratio(sum(lines.net, Decimal(0)), count),
        frequency=ratio(int(buyers.sum()), count),
        lifetime_windows=lifetime_windows,
        estimated_contribution_ltv=ratio(profit * lifetime_windows, count),
        customers=customers.reset_index().to_dict("records"),
    )


def retention(lines, filters, last_day):
    """Track distinct buyers from their first observed purchase in the full dataset."""
    purchases = lines[lines.delivered].drop_duplicates("order_id").copy()
    acquired = purchases[purchases.buyer_type == "new"]
    if acquired.empty:
        return []
    end = pd.Period(min(filters.end or last_day, last_day), freq="M")
    activity = pd.to_datetime(purchases.day).dt.to_period("M")
    output = []
    for month, cohort in acquired.groupby(pd.to_datetime(acquired.first_day).dt.to_period("M")):
        size = len(cohort)
        members = purchases.customer_id.isin(cohort.customer_id)
        active = purchases[members].groupby(activity[members]).customer_id.nunique()
        for age, period in enumerate(pd.period_range(month, end, freq="M")):
            buyers = int(active.get(period, 0))
            output.append(dict(cohort=str(month), age=age, size=size, active=buyers,
                               retention=ratio(buyers, size, 100)))
    return output
