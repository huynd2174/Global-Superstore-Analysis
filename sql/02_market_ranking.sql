-- Market performance: revenue share, margin and rank by revenue and by profit.
WITH market AS (
    SELECT
        market,
        SUM(sales)               AS revenue,
        SUM(profit)              AS profit,
        COUNT(DISTINCT order_id) AS orders,
        AVG(discount)            AS avg_discount
    FROM sales
    GROUP BY market
)
SELECT
    market,
    ROUND(revenue, 2)                                 AS revenue,
    ROUND(revenue / SUM(revenue) OVER (), 4)          AS revenue_share,
    ROUND(profit, 2)                                  AS profit,
    ROUND(profit / revenue, 4)                        AS profit_margin,
    ROUND(avg_discount, 4)                            AS avg_discount,
    orders,
    RANK() OVER (ORDER BY revenue DESC)               AS revenue_rank,
    RANK() OVER (ORDER BY profit / revenue DESC)      AS margin_rank
FROM market
ORDER BY revenue DESC;
