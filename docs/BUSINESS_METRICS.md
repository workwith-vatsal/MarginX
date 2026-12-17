# Financial contract for snapshot acceptance

Use INR excluding GST and group by original order date in Asia/Kolkata. Attribute later refunds and costs back to the order cohort as of the dataset cutoff. This supports unit economics. It does not reproduce a cash ledger. Exclude customer shipping income from the first dataset and flag unsupported charges on import.

| Measure | Definition |
| --- | --- |
| Orders | Distinct placed orders, including cancellations and failures |
| Gross sales | Delivered quantity × original unit price, including goods later returned |
| Net sales | Gross sales less delivered merchandise discounts and recognised merchandise refunds |
| COGS | Delivered inventory cost less recoverable value of returned units |
| Gross profit | Net sales less COGS |
| Contribution profit | Gross profit less actual outbound and reverse freight, fulfilment and processing fees across all outcomes |
| Contribution margin | 100 × contribution profit / net sales |
| Average order value | Net sales / distinct originally delivered orders, including later returns |
| Return rate | 100 × distinct delivered orders with any accepted return / distinct delivered orders |
| COD failure rate | 100 × failed COD deliveries / attempted COD orders with terminal outcomes |

Treat a zero denominator as unavailable. Exclude pre-dispatch cancellations from attempted COD. Failed and cancelled orders carry no merchandise sales, discounts, refunds or COGS. Assume their inventory is fully recovered in the first model. Count any actual costs they incur. Flag unresolved orders separately. Report the snapshot cutoff because recent cohorts may have had less time to return goods.

Allocate order-level discounts and expenses by original line value, using quantity if all values are zero. Round allocated shares down to paise and assign leftover paise by largest fractional remainder with line number as tie breaker. Preserve source totals. Missing required values block ingestion.

For leakage, assign each actual expense component to one primary cause. Show product, customer and geographic cuts as overlapping diagnostics. Present foregone profit and policy scenarios separately from observed costs.

## Independent acceptance example for Milestone 1

All figures below are illustrative INR test inputs. Each row is a single COD order. Fees and fulfilment are explicitly zero.

| Outcome | List | Applied sale discount | Refund | Delivered cost | Recovered | Total freight |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Delivered | 1000 | 100 | 0 | 500 | 0 | 60 |
| Returned | 500 | 50 | 450 | 250 | 200 | 90 |
| Failed | 800 | 0 | 0 | 0 | 0 | 70 |
| Cancelled before dispatch | 400 | 0 | 0 | 0 | 0 | 0 |

Expected gross sales ₹1,500, discounts ₹150, refunds ₹450, net sales ₹900, COGS ₹550, gross profit ₹350 and contribution ₹130 after ₹220 freight. Expected margin 14.44%, AOV ₹450, return rate 50% and COD failure rate 1/3. The independent fixture in backend/tests/test_finance.py checks these expectations against the reference calculation in backend/app/datasets/reconcile.py.
