-- Revenue and profit by region (joins facts to the geography dimension).
SELECT g.region, SUM(i.sales) AS revenue, SUM(i.profit) AS profit
FROM order_items AS i
JOIN orders AS o ON o.order_id = i.order_id
JOIN geographies AS g ON g.geography_id = o.geography_id
GROUP BY g.region
ORDER BY revenue DESC;

-- Monthly trend using a CTE.
WITH monthly AS (
  SELECT DATE_FORMAT(o.order_date, '%Y-%m-01') AS month_start,
         SUM(i.sales) AS revenue, SUM(i.profit) AS profit
  FROM orders AS o
  JOIN order_items AS i ON i.order_id = o.order_id
  GROUP BY DATE_FORMAT(o.order_date, '%Y-%m-01')
)
SELECT month_start, revenue, profit,
       profit / NULLIF(revenue, 0) AS profit_margin
FROM monthly
ORDER BY month_start;

-- Category-level year-over-year revenue using a window function.
WITH yearly AS (
  SELECT p.category, YEAR(o.order_date) AS order_year, SUM(i.sales) AS revenue
  FROM order_items AS i
  JOIN orders AS o ON o.order_id = i.order_id
  JOIN products AS p ON p.product_id = i.product_id
  GROUP BY p.category, YEAR(o.order_date)
)
SELECT category, order_year, revenue,
       LAG(revenue) OVER (PARTITION BY category ORDER BY order_year) AS prior_year_revenue,
       (revenue - LAG(revenue) OVER (PARTITION BY category ORDER BY order_year))
         / NULLIF(LAG(revenue) OVER (PARTITION BY category ORDER BY order_year), 0) AS yoy_growth
FROM yearly
ORDER BY category, order_year;

-- Ranked products and cumulative revenue contribution (Pareto analysis).
WITH product_sales AS (
  SELECT p.product_id, p.product_name, SUM(i.sales) AS revenue, SUM(i.profit) AS profit
  FROM order_items AS i
  JOIN products AS p ON p.product_id = i.product_id
  GROUP BY p.product_id, p.product_name
)
SELECT product_id, product_name, revenue, profit,
       SUM(revenue) OVER (ORDER BY revenue DESC, product_id) AS cumulative_revenue,
       SUM(revenue) OVER () AS total_revenue
FROM product_sales
ORDER BY revenue DESC;

-- Customers with sales/profit rollups.
SELECT c.customer_id, c.customer_name, c.segment,
       COUNT(DISTINCT o.order_id) AS order_count,
       SUM(i.sales) AS revenue, SUM(i.profit) AS profit
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
JOIN order_items AS i ON i.order_id = o.order_id
GROUP BY c.customer_id, c.customer_name, c.segment
ORDER BY revenue DESC;
