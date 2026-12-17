-- Yearly KPIs with year-over-year growth (window function LAG).
WITH yearly AS (
    SELECT
        order_year,
        SUM(sales)                         AS revenue,
        SUM(profit)                        AS profit,
        COUNT(DISTINCT order_id)           AS orders,
        COUNT(DISTINCT customer_key)       AS active_customers,
        SUM(quantity)                      AS units
    FROM sales
    GROUP BY order_year
)
SELECT
    order_year,
    ROUND(revenue, 2)                                              AS revenue,
    ROUND(profit, 2)                                               AS profit,
    ROUND(profit / revenue, 4)                                     AS profit_margin,
    orders,
    active_customers,
    ROUND(revenue / orders, 2)                                     AS avg_order_value,
    ROUND(revenue / LAG(revenue) OVER (ORDER BY order_year) - 1, 4) AS revenue_yoy,
    ROUND(profit  / LAG(profit)  OVER (ORDER BY order_year) - 1, 4) AS profit_yoy
FROM yearly
ORDER BY order_year;
