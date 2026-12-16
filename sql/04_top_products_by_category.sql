-- Top 5 products by revenue within each category, with their profit contribution.
WITH product AS (
    SELECT
        category,
        product_name,
        SUM(sales)    AS revenue,
        SUM(profit)   AS profit,
        SUM(quantity) AS units
    FROM sales
    GROUP BY category, product_name
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (PARTITION BY category ORDER BY revenue DESC) AS rank_in_category
    FROM product
)
SELECT
    category,
    rank_in_category,
    product_name,
    ROUND(revenue, 2)          AS revenue,
    ROUND(profit, 2)           AS profit,
    ROUND(profit / revenue, 4) AS profit_margin,
    units
FROM ranked
WHERE rank_in_category <= 5
ORDER BY category, rank_in_category;
