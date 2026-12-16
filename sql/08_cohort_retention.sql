-- Yearly acquisition cohorts: share of each cohort that ordered again
-- 0, 1, 2, 3 years after the year of their first order.
WITH first_year AS (
    SELECT customer_key, MIN(order_year) AS cohort_year
    FROM sales
    GROUP BY customer_key
),
activity AS (
    SELECT DISTINCT s.customer_key, f.cohort_year, s.order_year - f.cohort_year AS years_since_first
    FROM sales s
    JOIN first_year f USING (customer_key)
),
cohort_size AS (
    SELECT cohort_year, COUNT(*) AS customers
    FROM first_year
    GROUP BY cohort_year
)
SELECT
    a.cohort_year,
    c.customers                                         AS cohort_customers,
    a.years_since_first,
    COUNT(*)                                            AS active_customers,
    ROUND(COUNT(*) / c.customers, 4)                    AS retention_rate
FROM activity a
JOIN cohort_size c USING (cohort_year)
GROUP BY a.cohort_year, c.customers, a.years_since_first
ORDER BY a.cohort_year, a.years_since_first;
