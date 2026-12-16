-- The original report's customer DAX measures, per year, rebuilt in SQL and corrected.
-- Counted per customer account (customer_key).
--
-- In the .pbix, DimCustomer[FirstOrderDate] / [FirstOrderDateKey] are measures:
--   CALCULATE(MINX(FactSales, RELATED(DimDateFull[...])), ALLEXCEPT(DimCustomer, DimCustomer[Customer ID]))
-- ALLEXCEPT only clears DimCustomer, so under a year filter they return the first
-- order *in that year*, not the first order ever. As a result, with Year on a visual:
--   New Customers Count     = customers who ordered in the year (all active customers)
--   Retained Customers Count = customers who did NOT order in the year
--     (their FirstOrderDateKey is BLANK, and BLANK < MIN(DateKey) is TRUE)
-- The *_original_dax columns reproduce that behaviour; the other columns are the
-- intended definitions. At the grand total (no date filter) both versions agree.
WITH first_order AS (
    SELECT customer_key, MIN(order_date) AS first_order_date
    FROM sales
    GROUP BY customer_key
),
lines AS (
    SELECT s.*, YEAR(s.order_date) AS yr, YEAR(f.first_order_date) AS first_year
    FROM sales s
    JOIN first_order f USING (customer_key)
),
yearly AS (
    SELECT
        yr                                                              AS order_year,
        COUNT(DISTINCT customer_key)                                    AS active_customers,
        COUNT(DISTINCT CASE WHEN first_year = yr THEN customer_key END) AS new_customers,
        COUNT(DISTINCT CASE WHEN first_year < yr THEN customer_key END) AS returning_customers,
        SUM(CASE WHEN first_year = yr THEN sales END)                   AS sales_from_new_customers,
        SUM(CASE WHEN first_year = yr THEN profit END)                  AS profit_from_new_customers,
        SUM(sales)                                                      AS revenue
    FROM lines
    GROUP BY yr
)
SELECT
    y.order_year,
    y.active_customers,
    y.new_customers,
    y.returning_customers,
    ROUND(y.sales_from_new_customers, 2)                          AS sales_from_new_customers,
    ROUND(y.profit_from_new_customers, 2)                         AS profit_from_new_customers,
    ROUND(y.sales_from_new_customers / y.revenue, 4)              AS new_customer_revenue_share,
    y.active_customers                                            AS new_customers_original_dax,
    (SELECT COUNT(*) FROM first_order) - y.active_customers       AS retained_customers_original_dax
FROM yearly y
ORDER BY y.order_year;
