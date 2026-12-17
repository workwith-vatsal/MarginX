-- Seed 42. A product may share an order with another product.
-- Allocate before grouping, then divide the totals to get weighted margin.
WITH products_in_scope AS (
    SELECT p.sku, p.name, count(DISTINCT f.order_id) AS orders,
           sum(f.net) AS net_sales, sum(f.contribution) AS contribution
    FROM line_facts AS f
    JOIN datasets AS d USING (dataset_id)
    JOIN products AS p USING (dataset_id, product_id)
    WHERE d.synthetic
      AND d.digest = 'dfe8528372be36359da67d11d502426519f28a8383580e698e1c256abee2b014'
    GROUP BY p.sku, p.name
    HAVING bool_and(f.complete)
)
SELECT sku, name, orders, net_sales, contribution,
       round(100 * contribution / nullif(net_sales, 0), 2) AS margin_pct,
       rank() OVER (ORDER BY net_sales DESC) AS sales_rank,
       rank() OVER (ORDER BY contribution DESC) AS profit_rank
FROM products_in_scope
ORDER BY profit_rank, sku;
