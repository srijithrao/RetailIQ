"""Parameterized analytical SQL examples for SQLite and MySQL."""


def query_definitions(dialect: str) -> list[dict[str, str]]:
    """Return dialect-specific SQL that runs against the normalized schema."""
    if dialect not in {"sqlite", "mysql"}:
        raise ValueError(f"SQL analysis does not support dialect: {dialect}")

    month_expr = (
        "strftime('%Y-%m-01', o.order_date)"
        if dialect == "sqlite"
        else "DATE_FORMAT(o.order_date, '%Y-%m-01')"
    )
    year_expr = (
        "CAST(strftime('%Y', o.order_date) AS INTEGER)"
        if dialect == "sqlite"
        else "YEAR(o.order_date)"
    )
    filters = """
WHERE o.order_date >= :start_date
  AND o.order_date < :end_date
  AND (:region = 'All' OR g.region = :region)
  AND (:segment = 'All' OR c.segment = :segment)
  AND (:category = 'All' OR p.category = :category)
"""
    joins = """
FROM order_items AS i
JOIN orders AS o ON o.order_id = i.order_id
JOIN customers AS c ON c.customer_id = o.customer_id
JOIN geographies AS g ON g.geography_id = o.geography_id
JOIN products AS p ON p.product_id = i.product_id
"""
    return [
        {
            "id": "regional",
            "label": "Regional revenue & profitability",
            "description": "Joins order facts to region and product dimensions, then aggregates sales and profit.",
            "sql": f"""
SELECT g.region, SUM(i.sales) AS revenue, SUM(i.profit) AS profit,
       SUM(i.profit) / NULLIF(SUM(i.sales), 0) AS profit_margin,
       COUNT(DISTINCT o.order_id) AS orders
{joins}
{filters}
GROUP BY g.region
ORDER BY revenue DESC
""".strip(),
        },
        {
            "id": "monthly",
            "label": "Monthly revenue trend (CTE)",
            "description": "Uses a CTE to aggregate monthly revenue and profit for the current filters.",
            "sql": f"""
WITH monthly AS (
  SELECT {month_expr} AS month_start,
         SUM(i.sales) AS revenue, SUM(i.profit) AS profit
  {joins}
  {filters}
  GROUP BY {month_expr}
)
SELECT month_start, revenue, profit,
       profit / NULLIF(revenue, 0) AS profit_margin
FROM monthly
ORDER BY month_start
""".strip(),
        },
        {
            "id": "yearly",
            "label": "Category YoY growth (window function)",
            "description": "Uses LAG to compare each category's annual revenue with its prior year.",
            "sql": f"""
WITH yearly AS (
  SELECT p.category, {year_expr} AS order_year, SUM(i.sales) AS revenue
  {joins}
  {filters}
  GROUP BY p.category, {year_expr}
)
SELECT category, order_year, revenue,
       LAG(revenue) OVER (PARTITION BY category ORDER BY order_year) AS prior_year_revenue,
       (revenue - LAG(revenue) OVER (PARTITION BY category ORDER BY order_year))
         / NULLIF(LAG(revenue) OVER (PARTITION BY category ORDER BY order_year), 0) AS yoy_growth
FROM yearly
ORDER BY category, order_year
""".strip(),
        },
        {
            "id": "pareto",
            "label": "Product revenue Pareto (window function)",
            "description": "Ranks filtered products and calculates cumulative revenue and its share.",
            "sql": f"""
WITH product_sales AS (
  SELECT p.product_id, p.product_name,
         SUM(i.sales) AS revenue, SUM(i.profit) AS profit
  {joins}
  {filters}
  GROUP BY p.product_id, p.product_name
)
SELECT product_id, product_name, revenue, profit,
       SUM(revenue) OVER (
         ORDER BY revenue DESC, product_id
         ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS cumulative_revenue,
       SUM(revenue) OVER () AS total_revenue,
       SUM(revenue) OVER (
         ORDER BY revenue DESC, product_id
         ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) / NULLIF(SUM(revenue) OVER (), 0) AS cumulative_share
FROM product_sales
ORDER BY revenue DESC
""".strip(),
        },
        {
            "id": "customers",
            "label": "Customer value by segment",
            "description": "Joins customers, orders and product lines to summarize distinct orders and value.",
            "sql": f"""
SELECT c.customer_id, c.customer_name, c.segment,
       COUNT(DISTINCT o.order_id) AS orders,
       SUM(i.sales) AS revenue, SUM(i.profit) AS profit
{joins}
{filters}
GROUP BY c.customer_id, c.customer_name, c.segment
ORDER BY revenue DESC
""".strip(),
        },
    ]
