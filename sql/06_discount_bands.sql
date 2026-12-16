-- Profitability by discount band. Descriptive only: discount levels are not
-- randomly assigned, so differences are associations, not causal effects.
SELECT
    CASE
        WHEN discount = 0     THEN '0%'
        WHEN discount <= 0.10 THEN '1-10%'
        WHEN discount <= 0.20 THEN '11-20%'
        WHEN discount <= 0.30 THEN '21-30%'
        WHEN discount <= 0.50 THEN '31-50%'
        ELSE '>50%'
    END                                             AS discount_band,
    MIN(discount)                                   AS band_min,
    COUNT(*)                                        AS line_items,
    ROUND(SUM(sales), 2)                            AS revenue,
    ROUND(SUM(profit), 2)                           AS profit,
    ROUND(SUM(profit) / SUM(sales), 4)              AS profit_margin,
    ROUND(AVG(CASE WHEN profit < 0 THEN 1 ELSE 0 END), 4) AS loss_line_share
FROM sales
GROUP BY 1
ORDER BY band_min;
