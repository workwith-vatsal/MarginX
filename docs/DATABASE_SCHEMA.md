# PostgreSQL schema · revision 002

Alembic revision 001 uses the frozen SQLAlchemy Core model in backend/app/db/schema_v1.py. Add a new revision for future changes. The loader treats accepted datasets as immutable. Every business table prefixes primary and foreign keys with dataset_id to prohibit cross-dataset joins.

| Relation | Grain and key within dataset | Main attributes and links |
| --- | --- | --- |
| datasets | Global UUID dataset_id | name, synthetic flag, seed, source digest, generator version, created_at |
| import_runs | Global UUID run_id, nullable dataset link | digest, status, JSON table counts, timestamp |
| customers | customer_id | pseudonymous reference |
| products | product_id | unique SKU, name, category |
| locations | location_id | state, city, postal code as text |
| orders | order_id | customer_id, destination location_id, ordered_at, final status, COD or prepaid |
| order_items | order_id + line_no | product_id, quantity, list unit price, unit cost snapshot, GST rate and tax amount |
| discounts | discount_id | order_id + line_no, promotion, allocated amount |
| payments | payment_event_id | order_id, event type, principal, processing fee, event time |
| shipments | shipment_id | order_id, direction, carrier, outcome, actual freight, fulfilment cost, attempt date |
| returns | return_id | order_id + line_no, quantity, reason, recovered inventory value, received_at |
| refund_lines | refund_id | order_id + line_no, required matching return_id, merchandise refund amount and recognition date |

Use composite constraints to match refunds to the same returned line. Payments record cash movements. Only refund_lines reduce recognised sales. Record shipment charges once per billed movement. Require explicit verified zero amounts or a validated absence of an inapplicable event. Reject incomplete cost coverage.

## Integrity and access

- Use NUMERIC(18,2) for INR amounts, exact decimal rates and timestamptz for events. Require positive quantities, nonnegative amounts and constrained status values.
- Check cumulative discounts, refunds, returned quantities and recovered value across rows during import. Reject impossible event sequences, orphan references and inconsistent delivery/payment outcomes.
- Index orders by dataset and ordered_at, customer, destination and status. Index items by dataset and product. Index child event joins by dataset, order and line where relevant. Use a unique accepted source digest to detect repeat uploads.
- Delete a confirmed dataset in one transaction, cascading only its business records. Retain a minimal import audit with a nullable dataset reference.

## Analytical projections · revision 002

The [SQL views](../backend/migrations/versions/002_facts.sql) provide line_facts for product economics and order_facts for distinct order counts, AOV and delivery outcomes. Each full order reconciles to the paise after freight, fulfilment and fee allocation. Never sum both facts together. See [analytics methodology](ANALYTICS_METHODOLOGY.md).

For Power BI, expose date, customer, geography and dataset dimensions to both facts, and product to the line fact. Use single-direction one-to-many relationships. For product-specific rates use distinct eligible order IDs on filtered lines. Keep operational event tables out of the default dashboard joins.

Reports builds [seven export tables](POWER_BI_GUIDE.md) on demand from the selected analytical scope. FactOrder is regrouped from the selected FactLine records so product filters preserve allocated costs. The existing views remain the database source. There is no second persisted copy to refresh.
