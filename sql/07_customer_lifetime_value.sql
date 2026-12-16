-- Customer lifetime revenue and profit over the 2012-2015 window,
-- with each customer's revenue percentile inside their market.
WITH customer AS (
    SELECT
        customer_key,
        ANY_VALUE(customer_name)         AS customer_name,
        ANY_VALUE(market)                AS market,
        ANY_VALUE(segment)               AS segment,
        MIN(order_date)                  AS first_order,
        MAX(order_date)                  AS last_order,
        COUNT(DISTINCT order_id)         AS orders,
        SUM(sales)                       AS lifetime_revenue,
        SUM(profit)                      AS lifetime_profit
    FROM sales
    GROUP BY customer_key
)
SELECT
    *,
    DATE_DIFF('day', first_order, last_order)                                   AS tenure_days,
    ROUND(lifetime_revenue / orders, 2)                                         AS avg_order_value,
    ROUND(PERCENT_RANK() OVER (PARTITION BY market ORDER BY lifetime_revenue), 4) AS revenue_percentile_in_market
FROM customer
ORDER BY lifetime_revenue DESC, customer_key;
