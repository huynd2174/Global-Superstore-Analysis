# Methodology

This document explains *why* each analytical choice was made. Results are in the notebook and `reports/metrics/key_metrics.json`.

## 1. Data cleaning

The "with errors" workbook contains injected problems. Every rule in `clean()` is logged and followed by `validate()`, which fails the run if any check breaks.

* **Order dates from the Order ID.** The last five digits of every Order ID are an Excel date serial. 115 Order Dates disagree with it, and *all 115* become equal after swapping day and month. Because the explanation covers every mismatch, the Order ID is used as the source of truth instead of guessing which dates are wrong.
* **Ship dates.** Real lags are 0-7 days. A lag outside that window is repaired by a day/month swap; after the fix no invalid lag remains.
* **Duplicates.** Rows sharing a Row ID are dropped only after confirming that they are identical once whitespace, case and number formats are normalised (512 of 512).
* **Corrupted numbers.** Values outside plausible ranges (Sales outside $0.10-$25,000, Quantity outside 1-100, |Profit| > $10,000) are corrupted cells such as `7.8e12`. They are set to missing and rebuilt: Sales from the product's median list price, Profit from the sub-category's median margin at the same discount. Only 10 cells are affected.
* **Labels.** Variants of a label are mapped to its most common mixed-case spelling; labels that only exist in upper/lower case in several variants are title-cased; single-spelling labels such as `LATAM` are kept.

## 2. Customer identity

`Customer ID` adds a regional digit for US customers, so one US customer can have up to four IDs and 11 orders mix two of them. The Order ID's customer segment (`AB10015140` = customer `AB-10015` + country code `140`) has no regional digit. It gives 793 US customers, which matches the standard US Superstore dataset, and each key maps to one country and one name. A "customer" is therefore a customer account in one country; outside the US the dataset reuses the same ~800 names in every country, so the same person cannot be followed across countries.

## 3. Exploratory analysis

Aggregates are sales-weighted (margin = Σprofit / Σsales), never averages of line margins, so large and small lines count in proportion to revenue. Charts avoid dual axes; two measures of different scale are shown in separate panels.

## 4. SQL analytics

DuckDB runs in-process (no server) and reads the pandas DataFrame directly, so the same SQL files run on Kaggle, locally and in CI. Each query is checked in `tests/test_sql.py` against an equivalent pandas computation or an invariant (shares sum to 1, running totals end at yearly totals, cohort year 0 = 100%).

## 5. RFM segmentation

* Snapshot date: the day after the last order (2016-01-01).
* R and M: quintile scores on ranks (ties broken by order) so each score holds ~20% of customers.
* F: fixed bins (1, 2, 3, 4-5, 6+ orders). 70% of accounts have one order, so quintiles would assign different scores to identical behaviour.
* Segments are explicit rules (`rfm_segment()`), evaluated in priority order, so a marketer can read and change them.

## 6. K-Means clustering

* Features: Recency, log(1+Frequency), log(1+Monetary), standardised. Logs reduce the influence of a few very large customers; standardisation stops recency (in days) from dominating the distance.
* k: elbow and silhouette for k = 2..8. The silhouette peaks at k = 2, which only separates active from lapsed customers; within the actionable range 3-6 the best is k = 3 (0.35). Silhouette uses a fixed random sample of 5,000 customers to keep the run fast; KMeans uses `n_init=10` and a fixed seed.
* PCA is used only to draw the clusters in 2D (PC1 + PC2 explain 85% of the variance).
* Comparison with RFM: crosstab and Adjusted Rand Index (0 = chance agreement, 1 = identical). ARI = 0.49: agreement at the extremes, disagreement in the middle.

## 7. Retention and cohorts

Customers are assigned to the period (year or quarter) of their first order; retention in period N is the share of the cohort with at least one order in that period. Later cohorts are observed for fewer periods, so the matrices are triangular. The 365-day repeat rate only counts customers acquired at least 365 days before the end of the data.

## 8. Pareto and ABC

Products are sorted by revenue; class A covers the first 80% of cumulative revenue, B the next 15%, C the last 5%. A product is assigned by the cumulative share *before* it, so the product that crosses 80% is still class A.

## 9. Discount sensitivity

1. Margin by sub-category × discount band, and the first band in which each sub-category's aggregate margin is negative (bands with fewer than 30 lines are ignored).
2. OLS: `margin ~ Discount + C(sub_category) + C(market)` with HC1 robust standard errors. Fixed effects remove differences in average margin between products and markets. Discounts are still not randomly assigned (they may target slow-moving stock), so the coefficient is described as an association. In this synthetic dataset profit appears to be generated from the discount, which explains the high R² (0.74).

## 10. Market basket analysis

Baskets are orders with at least two different sub-categories (12,237 orders). For every pair: support = share of baskets containing both; confidence = P(B | A); lift = confidence / P(B). Lift ≈ 1 means the items co-occur as often as chance predicts. Sub-category level is used because individual products rarely repeat in baskets.

## 11. Forecasting

* Target: total monthly revenue (48 months).
* Models: naive, seasonal naive, seasonal naive × trailing 12-month growth, log-linear regression with trend and month dummies, damped Holt-Winters with multiplicative seasonality. Simple models are appropriate for 48 points and are easy to explain.
* Rolling origin: from month 25 onward, each model is fitted only on data before the origin and forecasts 1-3 months ahead.
* Selection on 2014 forecasts, reporting on 2015 forecasts. The 2015 score is never used to choose a model.
* WAPE = Σ|actual − forecast| / Σactual, robust to months with small revenue.
* The 6-month forecast refits the selected model on all data. The 80% range multiplies the point forecast by the 10th and 90th percentiles of actual/forecast ratios in the backtest.
* `tests/test_forecasting.py` verifies there is no look-ahead: changing future values never changes earlier forecasts.

## 12. Power BI star schema

The schema is the original report's model, ported from its Power Query code (`original_model.py`): `FactSales` (one row per order line) joins to `DimCustomer` (Customer ID), `DimProduct` (Product ID), `DimGeography`, `DimShipMode`, `DimOrderPriority` and `DimDateFull` (order date; ship date as an inactive relationship). Integrity checks confirm every foreign key exists, the fact grain is unique and no shipping duration is negative. `DimCustomer[Customer Key]` is added for per-person counts.
