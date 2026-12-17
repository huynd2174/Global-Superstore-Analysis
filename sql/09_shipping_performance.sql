-- Shipping lead time and cost by market and ship mode (order level).
WITH orders AS (
    SELECT
        order_id,
        ANY_VALUE(market)      AS market,
        ANY_VALUE(ship_mode)   AS ship_mode,
        MAX(shipping_days)     AS shipping_days,
        SUM(shipping_cost)     AS shipping_cost,
        SUM(sales)             AS revenue
    FROM sales
    GROUP BY order_id
)
SELECT
    market,
    ship_mode,
    COUNT(*)                                     AS orders,
    ROUND(AVG(shipping_days), 2)                 AS avg_shipping_days,
    QUANTILE_CONT(shipping_days, 0.9)            AS p90_shipping_days,
    ROUND(SUM(shipping_cost) / SUM(revenue), 4)  AS shipping_cost_to_revenue
FROM orders
GROUP BY market, ship_mode
ORDER BY market, avg_shipping_days;
