# Profit leakage and scenario modelling

Use the same dataset and filters as the [analytical engine](ANALYTICS_METHODOLOGY.md). All calculations use INR excluding GST. Keep the snapshot provenance and scope visible when interpreting results. A product filter retains only its allocated share of order expenses. An order counts once in a finding even when multiple lines qualify.

## Profit Leakage

The review thresholds below are illustrative management assumptions. They have not been calibrated against a real merchant. Within each view, the largest impact ranks first. Positive impacts at or above 1% of filtered net sales are high, from 0.25% to below 1% are medium, and smaller amounts are low. A positive loss with zero sales is high. Zero amounts are clear. Missing comparison bases are unavailable. Causes are hypotheses for investigation.

Only the following five components enter the observed total. They are expenses already reflected in contribution profit. Never subtract them from profit again. The total is an amount to investigate. Some of these costs may be unavoidable.

| Component | Calculation and ownership |
| --- | --- |
| Returns | Returned quantity × unit cost less recovered inventory value. Only impaired lines count. Merchandise refunds are already deducted from sales. |
| Failed COD | All selected shipping, fulfilment and processing costs on failed COD attempts. Excludes cancelled and prepaid orders. |
| Shipping | Sum of positive freight excess over ₹100 per originally delivered order, including reverse charges. |
| Payment processing | Sum of positive fees above 2% of discounted merchandise before refunds per originally delivered order. |
| Fulfilment | Sum of positive fulfilment costs above ₹24 per originally delivered order. |

The last three rules use separate components on delivered orders only. Failed COD costs cannot appear in those rules. A return can incur several distinct expenses. The headline order count is the union of flagged order IDs. The product and state lists show up to five names ranked by affected line count.

### Separate comparisons

- Deep discounts estimate forgone revenue from the portion of line discounts above 15% of list price on retained units, holding volume and costs fixed. The estimate ignores demand elasticity.
- Pre-dispatch cancellations multiply cancelled orders by positive average delivered contribution. This assumes full conversion at the same mix. It is an optimistic opportunity estimate.
- Product gaps measure positive contribution shortfalls against 10% of net sales per SKU.
- Regional gaps compare each state with the filtered overall contribution margin. A filter containing only one state removes the cross-state comparison.
- Customer segments measure the magnitude of negative contribution by frequency segment, including customers without successful purchases.

The last three comparisons can describe identical transactions from different angles. Neither they nor the two opportunities are added to observed expenses. Changing the filters changes the comparison population.

## Decision Simulator

Compare up to four temporary plans against one immutable baseline. Edit only the assumptions you want to change. Rates and shipping inputs default to two decimal places. An omitted input or a value matching the displayed baseline preserves the original unrounded economics. Edits clear previous estimates. Changing scope or leaving the screen clears the plans.

1. Split the matching order lines into delivered baskets with no matching return, delivered baskets with a matching return, failed COD and fixed outcomes. Keep all selected lines of a partially returned order in the same basket.
2. A new COD failure rate sets expected failures to eligible COD attempts × target rate. Add the reduction in failures to delivered orders. Demand, cancellations and prepaid failures stay fixed.
3. Apply the target return rate to expected deliveries, or retain the observed ratio. Scale each group's gross sales, discounts, refunds, COGS, freight, fulfilment and fees by expected count divided by original count. Fixed outcomes keep weight one. This assumes newly delivered orders have the pooled delivered basket mix. Expected order counts may be fractional.
4. A discount override sets total discounts to projected gross sales × target rate. Refunds scale with the change in paid merchandise after discount. It does not stimulate additional demand.
5. A shipping override replaces all modelled freight with the target average times the original count of dispatched orders, including failures. Enter an all-in amount covering reverse journeys too. Without an override, the outcome mix determines freight.
6. Relative product cost and fee changes scale projected net COGS and payment fees separately. Fee schedules are not automatically repriced when sales change. Round each monetary component to paise, half up. Recalculate net sales, gross profit and contribution using the [financial contract](BUSINESS_METRICS.md).
7. Profit delta equals projected minus baseline contribution. Percentage change divides by the absolute baseline contribution. A positive delta on a negative baseline means a smaller loss or a move to profit. A zero denominator yields no percentage.

Rate controls require observations for both outcomes. A status filter disables both outcome controls. Other unavailable inputs are disabled when their basis is missing. Partial-product scopes use allocated costs per matching dispatch. The simulator does not estimate demand, implementation costs, confidence intervals or causal effects.

## Reproducible shipping check

In the full seed 42 synthetic sample, 10,590 delivered orders plus 906 failed attempts give 11,496 dispatches. At ₹80 per dispatch, freight becomes ₹919,680.00. Subtracting that from ₹1,086,728.00 gives ₹167,048.00 of hypothetical savings. Contribution increases from ₹4,982,802.66 to ₹5,149,850.66, or 3.35%. The comparison is a static calculation, not an achieved result.
