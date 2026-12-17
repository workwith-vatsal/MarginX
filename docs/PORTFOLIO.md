# MarginX | Where does a rupee of sales go?

**Portfolio case study · Synthetic India 2025 · INR excluding GST**

An e-commerce team has a promotion slot and a carrier negotiation coming up. Which products should it investigate first? How much could a freight change matter? MarginX answers the accounting questions with observed transactions and makes the behavioural assumptions explicit.

## Five-minute demonstration

Start the [local app](../README.md) and select **Synthetic India 2025**. Clear filters, use two decimal places and confirm the 1 January to 31 December 2025 order window. The observation cutoff is 22 January 2026 at midnight IST.

| Time | Screen and action | What to explain |
| --- | --- | --- |
| 0:00 | [Overview](http://127.0.0.1:5173/) · follow the monthly trend | ₹1,98,74,152.00 net sales yield ₹49,82,802.66 contribution. December sales fell 38.3% from November, yet contribution fell only 24.4%. Margin rose by 5.0 percentage points. These badges compare two months within the annual selection. |
| 0:45 | [Product Analytics](http://127.0.0.1:5173/products) · compare Pulse earbuds and Canvas backpack | Earbuds lead sales but earn 3.95% margin. The backpack leads contribution at ₹9,57,615.58. Laptop sleeve has the highest margin at 52.79%. The right ranking depends on the decision. |
| 1:30 | [Regional Analytics](http://127.0.0.1:5173/regions) · compare states | Tamil Nadu has a 14.26% return rate versus 10.68% in Maharashtra. Compare product mix and sample sizes before attributing the difference to operations. |
| 2:00 | [Customer Intelligence](http://127.0.0.1:5173/customers) · inspect repeat buyers | 3,063 of 5,840 buyers purchased at least twice, or 52.45%. Recent cohorts have less time to return. A blank future month is unobserved. |
| 2:30 | [Profit Leakage](http://127.0.0.1:5173/leakage) · open the return and COD findings | The five incurred components total ₹5,19,258.87 on 8,704 distinct orders. Failed COD deliveries cost ₹1,49,408 across 822 failures. These costs already reduced contribution. Do not subtract them again. |
| 3:15 | [Decision Simulator](http://127.0.0.1:5173/simulator) · keep Plan 1 unchanged, add a second plan, change Shipping per dispatch to 80 and compare | 11,496 dispatches × ₹80 = ₹9,19,680.00. Compared with ₹10,86,728.00 freight, this raises projected contribution by ₹1,67,048.00 to ₹51,49,850.66. The rate must cover reverse journeys too. |
| 4:15 | [Reports](http://127.0.0.1:5173/reports) · inspect the summary and download the PDF | Reports retain the observed baseline. Use the workbook Scope sheet to confirm filters. Open the [Power BI guide](POWER_BI_GUIDE.md) to explain the seven exported tables. |

**Recommendation.** Request all-in carrier quotes by zone. Pilot the proposed terms on comparable routes and monitor contribution per dispatch, delivery time, failed COD rate and reverse charges. A cheaper carrier could change all four. Separately test an earbud price floor with a control group and measure contribution per visitor so lower conversion counts against the proposal.

## SQL walkthrough

Run [product_review.sql](product_review.sql) against the migrated development database. From backend with the virtual environment installed, PowerShell can run the query without putting a password in the command line.

```powershell
. ./env.ps1
@'
import os
from pathlib import Path
from sqlalchemy import create_engine
with create_engine(os.environ["DATABASE_URL"]).connect() as db:
    for row in db.exec_driver_sql(Path("../docs/product_review.sql").read_text()):
        print(row)
'@ | ../.venv/Scripts/python.exe -
```

The query groups allocated lines by SKU, counts distinct orders and ranks the resulting groups twice. MX-001 should have sales rank 1 and profit rank 8. MX-008 should have ranks 2 and 1. Read the [view definitions](../backend/migrations/versions/002_facts.sql) to trace an allocated charge back to its order. Run the [integrity checks](TESTING.md) before interpreting a changed dataset.

## Interview questions

**Why start from contribution?** Gross profit excludes carrier, fulfilment and processing expenses. A failed delivery can have zero sales and negative contribution. Fixed overhead and acquisition spending are outside this model, so contribution cannot establish company-wide net income.

**Why two fact tables?** An order can contain several lines, two shipments and multiple payment events. Joining all three raw tables directly would repeat costs. The SQL first aggregates expenses per order and distributes integer paise across original line values. The largest remainders receive leftover paise. Line facts answer SKU questions. Order facts reconcile baskets. Both use dataset-scoped keys.

**How are refunds treated?** Deduct recognised merchandise refunds once from sales. Deduct recovered inventory value from delivered COGS. Payment principal would duplicate merchandise flows. A partially returned basket counts once in the order return rate. Use distinct returned orders divided by distinct delivered orders.

**How do you check accuracy?** A four-order [hand calculation](BUSINESS_METRICS.md) gives ₹130 contribution. A seeded generator makes a repeatable full sample. Separate checks compare the raw CSVs, PostgreSQL, API, UI and exported values. Validation rejects orphan lines, duplicate keys, missing freight and inconsistent refunds. A failed import rolls back together.

**Why avoid averaging margins?** One small product can earn a high percentage on very little revenue. Divide total contribution by total net sales for the selected population. When net sales are zero the margin is undefined. For failed COD alone the actual contribution is −₹1,49,408.00 even though the margin is blank.

**What would improve the model?** The simulator reweights historical outcomes with fixed demand. It cannot identify price elasticity or prove that a change caused incremental profit. Add anonymised traffic, exposure and acquisition costs, test policies on held-out groups and compare results over equal observation windows. Validate field coverage and licensing before using real data.

## Screenshot checklist

Use only the seeded sample. Keep the synthetic label, selected dates and units visible. Hide credentials and unrelated tabs. Capture at desktop width and check the menu and tables again at phone width. Use these captions when preparing the portfolio.

- [ ] **01 · Overview** — annual KPIs with the December versus November badges and monthly trend.
- [ ] **02 · Product mix** — sales leader and contribution leader with the margin column visible.
- [ ] **03 · Returns** — state comparison with rates and order counts.
- [ ] **04 · Retention** — repeat buyers and observed cohort months.
- [ ] **05 · Leakage** — expanded failed COD finding, measured costs and suggested action.
- [ ] **06 · Scenario** — unchanged plan beside ₹80 shipping, including the assumptions and estimated change. Capture before navigating away.
- [ ] **07 · Reports** — PDF first page and workbook Scope sheet matching the baseline.
- [ ] **08 · Validation** — preview a disposable invalid import and show its error without committing it.

- [ ] **09 · Power BI Desktop** — capture the local MarginX.pbix executive page and the two product rankings. Keep the synthetic label visible.

Describe the work as an independent synthetic-data project. The local Power BI Desktop report is a separate, self-contained copy of the seed snapshot. No online dashboard has been published.
