-- Frozen revision 002. All joins include dataset_id, even for event tables.
CREATE VIEW line_facts AS
WITH shipping AS (
    SELECT dataset_id, order_id, sum(freight) AS freight, sum(fulfilment) AS fulfilment,
           count(*) FILTER (WHERE direction = 'outbound') AS outward,
           count(*) FILTER (WHERE direction = 'reverse') AS inbound
    FROM shipments GROUP BY dataset_id, order_id
), payment AS (
    SELECT dataset_id, order_id, sum(fee) AS fees,
           count(*) FILTER (WHERE event = 'capture') AS captures,
           count(*) FILTER (WHERE event = 'refund') AS credits
    FROM payments GROUP BY dataset_id, order_id
), base AS (
    SELECT o.dataset_id, o.order_id, o.customer_id, o.location_id, o.method, o.status,
           o.ordered_at, (o.ordered_at AT TIME ZONE 'Asia/Kolkata')::date AS day,
           i.line_no, i.product_id, i.quantity, i.quantity * i.unit_price AS list_value,
           i.quantity * i.unit_cost AS inventory,
           o.status IN ('delivered','returned') AS delivered,
           o.status <> 'cancelled' AND o.method = 'cod' AS cod_attempt,
           coalesce(d.amount,0) AS discounts, d.promotion,
           coalesce(r.quantity,0) AS units_returned, r.reason,
           coalesce(r.recovered,0) AS recovered, coalesce(f.amount,0) AS refunds,
           coalesce(s.freight,0) AS freight, coalesce(s.fulfilment,0) AS fulfilment,
           coalesce(p.fees,0) AS fees,
           (i.line_no IS NOT NULL
            AND coalesce(s.outward,0) = (o.status <> 'cancelled')::int
            AND coalesce(s.inbound,0) = (o.status IN ('failed','returned'))::int
            AND coalesce(p.captures,0) = (o.status IN ('delivered','returned'))::int
            AND coalesce(p.credits,0) = (o.status = 'returned')::int
            AND (r.return_id IS NULL) = (f.refund_id IS NULL)) AS events_ok
    FROM orders o
    LEFT JOIN order_items i USING (dataset_id,order_id)
    LEFT JOIN shipping s USING (dataset_id,order_id)
    LEFT JOIN payment p USING (dataset_id,order_id)
    LEFT JOIN discounts d USING (dataset_id,order_id,line_no)
    LEFT JOIN returns r USING (dataset_id,order_id,line_no)
    LEFT JOIN refund_lines f USING (dataset_id,order_id,line_no,return_id)
), weights AS (
    SELECT b.*,
           CASE WHEN sum(list_value) OVER w > 0 THEN list_value ELSE quantity END AS weight,
           coalesce(nullif(sum(list_value) OVER w,0),sum(quantity) OVER w) AS total,
           bool_and(events_ok) OVER w AND
             (bool_or(units_returned > 0) OVER w = (status = 'returned')) AS complete
    FROM base b WINDOW w AS (PARTITION BY dataset_id,order_id)
), parts AS (
    -- Use exact division and remainders in paise. Allocate before product filtering.
    SELECT dataset_id, order_id, line_no, component, amount * 100 AS paise,
           div(amount * 100 * weight,total) AS share,
           mod(amount * 100 * weight,total) AS remainder
    FROM weights
    CROSS JOIN LATERAL (VALUES ('freight',freight), ('fulfilment',fulfilment),
                               ('fees',fees)) AS costs(component,amount)
), ranked AS (
    SELECT *, paise - sum(share) OVER w AS leftover,
           row_number() OVER (w ORDER BY remainder DESC,line_no) AS priority
    FROM parts WINDOW w AS (PARTITION BY dataset_id,order_id,component)
), allocated AS (
    SELECT dataset_id, order_id, line_no,
           sum((share + (priority <= leftover)::int) * 0.01)
               FILTER (WHERE component = 'freight') AS freight,
           sum((share + (priority <= leftover)::int) * 0.01)
               FILTER (WHERE component = 'fulfilment') AS fulfilment,
           sum((share + (priority <= leftover)::int) * 0.01)
               FILTER (WHERE component = 'fees') AS fees
    FROM ranked GROUP BY dataset_id,order_id,line_no
), amounts AS (
    SELECT dataset_id, order_id, line_no, customer_id, location_id, product_id,
           method, status, ordered_at, day, delivered, cod_attempt, complete,
           promotion, reason, units_returned, recovered,
           CASE WHEN delivered THEN quantity ELSE 0 END AS units,
           CASE WHEN delivered THEN list_value ELSE 0 END AS gross,
           discounts, refunds, CASE WHEN delivered THEN inventory - recovered ELSE 0 END AS cogs,
           a.freight, a.fulfilment, a.fees
    FROM weights LEFT JOIN allocated a USING (dataset_id,order_id,line_no)
), sales AS (
    SELECT *, gross - discounts - refunds AS net FROM amounts
)
SELECT *, net - cogs AS gross_profit,
       CASE WHEN complete THEN net - cogs - freight - fulfilment - fees END AS contribution
FROM sales;

CREATE VIEW order_facts AS
SELECT dataset_id,order_id,customer_id,location_id,method,status,ordered_at,day,
       delivered,cod_attempt,complete,sum(units) AS units,sum(units_returned) AS units_returned,
       sum(gross) AS gross,sum(discounts) AS discounts,sum(refunds) AS refunds,
       sum(net) AS net,sum(recovered) AS recovered,sum(cogs) AS cogs,
       sum(gross_profit) AS gross_profit,sum(freight) AS freight,
       sum(fulfilment) AS fulfilment,sum(fees) AS fees,sum(contribution) AS contribution
FROM line_facts
GROUP BY dataset_id,order_id,customer_id,location_id,method,status,ordered_at,day,
         delivered,cod_attempt,complete;
