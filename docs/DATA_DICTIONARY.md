# Synthetic India 2025 · generator 1.0

Seed 42 generates 12,000 orders during calendar 2025 in UTC+05:30. The observation cutoff is 22 January 2026 at midnight IST. All customers, transactions and operational patterns are fictional. GST rates are illustrative modelling inputs. Do not use them for tax filing.

## Snapshot contract

Each CSV represents a single snapshot identified by the parent directory digest. Within that folder, join on the integer keys below. In PostgreSQL include the UUID dataset_id in every join. Store postal codes as text. Money is INR to two decimal places, rounded half up. Timestamps include offsets.

| CSV | Columns and conventions |
| --- | --- |
| customers | customer_id, synthetic customer_code. No personal information |
| locations | location_id, city, state, postal_code. One representative delivery area per city |
| products | product_id, unique sku, name and category |
| orders | order_id, customer_id, location_id, ordered_at, final status and method (cod or prepaid) |
| order_items | order_id and line_no identify a line. product_id, quantity, unit_price before discount, unit_cost at order time, gst_rate in percentage points, gst_amount on delivered discounted line |
| discounts | discount_id, order_id, line_no, promotion and total line amount. No row means no promotion applied |
| payments | payment_event_id, order_id, event, event_at, positive GST-inclusive principal and nonnegative fee. Refund principal is a cash outflow |
| shipments | shipment_id, order_id, carrier, direction, outcome, event_at, actual freight and fulfilment per movement |
| returns | return_id, order_id, line_no, received_at, reason, quantity and total recovered inventory value |
| refund_lines | refund_id, order_id, line_no, return_id, recognised_at, tax-exclusive refunded amount |

Database-only datasets stores name, synthetic flag, seed, generator_version, cutoff, SHA-256 digest and created_at. The digest covers canonical ordered business records, excluding UUIDs and ingestion times. import_runs records run_id, dataset_id, digest, status, summary counts and created_at for accepted loads.

## Event rules

- Cancelled orders end before dispatch or collection. Failed orders have failed outbound and received reverse shipments with no capture. Both retain quoted item prices for context.
- Delivered orders have one successful outbound movement and one capture. Prepaid capture occurs at placement for successful orders, COD at delivery. The sample simplifies failed prepaid attempts to no settled cash.
- Returned means at least one delivered unit came back. Each returned line has one receipt and matching credit. A partial return refunds the corresponding fraction of discounted merchandise and tax. One reverse movement and one refund payment cover the order. Recovery is capped at returned cost.
- The generator uses a single promotion per line, a single capture and at most one refund payment per order. Missing required costs are errors. Zero fees on refund events are explicit. Absence of a discount is indistinguishable from an omitted promotion without a source control total.
- Order-level freight and fees must be counted once. See [business metrics](BUSINESS_METRICS.md) for allocation and rate denominators.

## Designed scenarios

October and November have higher order weights and extra discounts. Apparel has deeper promotions and higher return probabilities. Pulse earbuds have high order weight and a narrow price-to-cost spread. Patna and Lucknow have elevated COD failure probabilities. Guwahati has an additional freight premium and occasional surcharges. These are generator assumptions, not findings about real markets.
