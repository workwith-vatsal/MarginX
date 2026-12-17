# Analytics engine · revision 002

## Run and inspect

From backend with the environment loaded, run `python -m app.analytics.verify` using the project virtual environment. This is a read-only check of the default synthetic dataset. Application code can select any validated snapshot by UUID.

```python
from datetime import date
import os
from sqlalchemy import create_engine, text
from app.analytics.engine import Snapshot, Filters

with create_engine(os.environ["DATABASE_URL"]).connect() as conn:
    uid = conn.execute(text(
        "SELECT dataset_id FROM datasets WHERE synthetic ORDER BY created_at DESC LIMIT 1"
    )).scalar_one()
    snapshot = Snapshot(conn, uid)

q4 = snapshot.select(Filters(start=date(2025, 10, 1), end=date(2025, 12, 31)))
print(q4.summary())
print(q4.performance("state"))
print(q4.trend("month"))
print(q4.breakdown("method"))
print(q4.customers()["repeat_rate"])
print(q4.cohorts())
```

## Grain and accounting

[Revision 002](../backend/migrations/versions/002_facts.sql) aggregates payment and shipment events before joining to lines. Each expense type is summed per order, then split across original line values using integer paise and largest remainders. Quantity is the fallback for an all-zero basket. Smaller line numbers break ties. The line view uses only recognised merchandise refunds. Payment principal and GST stay outside profit. See [financial definitions](BUSINESS_METRICS.md).

The order view aggregates allocated amounts. Use either view alone for additive KPIs. Check the complete flag before using SQL directly. The Python engine rejects incomplete snapshots. Event coverage checks supplement ingestion validation. They cannot identify an unrecorded discount without external source controls.

Snapshot loads one dataset into memory and reuses its exact Decimal amounts across filters. Dates are inclusive IST placement dates. Filters intersect. Product and category selections retain only matching lines and their allocated costs. A status filter applies to the full order, but a product return requires a return on that product. Distinct order counts overlap across products, promotions and reasons. Add money across groups and recompute ratios from underlying rows.

## Sales, products and regions

- summary returns totals, denominators and rates. A zero denominator produces None. Delivery failure uses all non-cancelled attempts. Failed COD cost sums actual expenses on failed COD orders and excludes potential lost sales.
- breakdown supports product, category, state, city, status, method, promotion, reason, segment and buyer_type. A return reason groups affected lines only. It does not establish causality.
- performance ranks by contribution, descending. The high-sales flag compares net sales with the first value of the upper quarter of the sorted groups, including ties. It also requires a margin below the filtered overall margin. Small group counts can make this label unstable.
- Discount dependency measures delivered orders with any matching discounted line divided by delivered orders. Discount rate is total discount over gross sales. Discounted net includes only promoted lines. These metrics cannot establish incremental demand.
- trend compares observed adjacent calendar months or quarters. Growth is 100 times the change in net sales divided by prior net sales. Missing or zero prior sales give no percentage. Contribution change is an INR difference. Boundary periods can be partial and are not annualised.

## Customer assumptions

An originally delivered order counts as a purchase even if later returned. First purchase is the earliest observed successful order in the full dataset, with order ID breaking timestamp ties. buyer_type classifies orders. A buyer can appear in both new and returning order groups. new_buyers counts scoped buyers whose first observed purchase is included. Prior history outside the dataset is unknown.

Frequency segments within the filter are no purchase, single (1), repeat (2–3) and frequent (4+). Repeat rate counts all buyers with at least two purchases over unique buyers. Frequency and average spending divide delivered orders and net sales respectively by those buyers. Customer contribution includes costs on failed orders. Customers with no purchases retain their losses in segment and portfolio totals.

Estimated contribution LTV is observed contribution of buyers divided by buyer count, multiplied by an assumed number of similar observation windows. The default is one window. It excludes non-buyers, assumes unchanged purchasing and costs, and applies no retention curve, acquisition expense or discounting. This is an illustrative proxy with no predictive validation.

Monthly retention tracks distinct active buyers from the original acquisition cohort each month. Only customers whose first purchase passes the filters enter a cohort. Empty activity months count as zero through the earlier of the selected end and last observed order month. Unobserved later months are omitted.

## Synthetic example

Pulse earbuds earned ₹8,165,732.40 in net sales and ₹322,794.52 contribution (3.95%). Canvas backpacks earned ₹2,137,571.80 and ₹957,615.58 respectively (44.80%). The example shows why ranking by contribution can change merchandising priorities. Both are generated products. No intervention or causal effect has been measured.
