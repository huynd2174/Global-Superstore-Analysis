-- Repeat-purchase rate and revenue per customer by market and segment.
WITH customer AS (
    SELECT
        customer_key,
        ANY_VALUE(market)        AS market,
        ANY_VALUE(segment)       AS segment,
        COUNT(DISTINCT order_id) AS orders,
        SUM(sales)               AS revenue
    FROM sales
    GROUP BY customer_key
)
SELECT
    market,
    segment,
    COUNT(*)                                              AS customers,
    ROUND(AVG(CASE WHEN orders > 1 THEN 1 ELSE 0 END), 4) AS repeat_rate,
    ROUND(AVG(orders), 2)                                 AS avg_orders,
    ROUND(AVG(revenue), 2)                                AS revenue_per_customer
FROM customer
GROUP BY market, segment
ORDER BY market, segment;
