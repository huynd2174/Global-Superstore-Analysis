-- Monthly revenue with running total (per year), 3-month moving average,
-- month-over-month and year-over-year growth.
WITH monthly AS (
    SELECT
        DATE_TRUNC('month', order_date) AS month,
        SUM(sales)  AS revenue,
        SUM(profit) AS profit
    FROM sales
    GROUP BY 1
)
SELECT
    month,
    ROUND(revenue, 2) AS revenue,
    ROUND(profit, 2)  AS profit,
    ROUND(SUM(revenue) OVER (PARTITION BY YEAR(month) ORDER BY month), 2)              AS ytd_revenue,
    ROUND(AVG(revenue) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS revenue_ma3,
    ROUND(revenue / LAG(revenue, 1)  OVER (ORDER BY month) - 1, 4)                       AS mom_growth,
    ROUND(revenue / LAG(revenue, 12) OVER (ORDER BY month) - 1, 4)                       AS yoy_growth
FROM monthly
ORDER BY month;
