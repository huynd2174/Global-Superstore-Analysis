-- Sub-categories ranked by revenue and by margin. High revenue with a low or
-- negative margin flags where sales volume is not converting into profit.
WITH sub AS (
    SELECT
        category,
        sub_category,
        SUM(sales)                                   AS revenue,
        SUM(profit)                                  AS profit,
        AVG(discount)                                AS avg_discount,
        AVG(CASE WHEN profit < 0 THEN 1 ELSE 0 END)  AS loss_line_share
    FROM sales
    GROUP BY category, sub_category
)
SELECT
    category,
    sub_category,
    ROUND(revenue, 2)                               AS revenue,
    ROUND(profit, 2)                                AS profit,
    ROUND(profit / revenue, 4)                      AS profit_margin,
    ROUND(avg_discount, 4)                          AS avg_discount,
    ROUND(loss_line_share, 4)                       AS loss_line_share,
    DENSE_RANK() OVER (ORDER BY revenue DESC)       AS revenue_rank,
    DENSE_RANK() OVER (ORDER BY profit / revenue)   AS margin_rank_low_first
FROM sub
ORDER BY revenue DESC;
