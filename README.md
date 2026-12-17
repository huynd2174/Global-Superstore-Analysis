# Global Retail Analytics: Customer Segmentation, Profitability and Business Intelligence

End-to-end analytics on 51,802 order lines (2012-2015) from the Global Superstore dataset: data cleaning with an audit trail, exploratory analysis, SQL analytics in DuckDB, RFM and K-Means customer segmentation, cohort retention, discount sensitivity, a backtested revenue forecast and a Power BI star schema. One notebook reproduces everything with **Run All**, on Kaggle or locally, on CPU, without API keys.

> **Status.** Tested on Kaggle up to commit 83eeef5: that notebook (with the original Power BI model port) passed a private Save & Run All on CPU (latest container image, 16 Dec 2026) in 83.9 s, with the same key metrics as the local run. Sections 10.13-10.14 (full original report re-run, quarterly margin drivers) were added later and are **not yet re-run on Kaggle**; they pass locally (full run ~41 s, 81 tests). Also tested locally on the full dataset and on the bundled 5,000-row sample. The Kaggle notebook is private, so no Kaggle link is published yet.

## Executive Summary

The retailer grew revenue by **23.9% a year** (from $2.26M in 2012 to $4.30M in 2015) but its profit margin never left the 11-12% band: growth came from volume, not better economics. The analysis traces most of the lost margin to one controllable lever, **deep discounting**: order lines discounted above 30% are 20% of all lines but cause **88%** of the $0.92M given away on loss-making lines. Customer retention is the second gap: **70%** of customer accounts ordered only once in four years. A transparent seasonal model forecasts monthly revenue with **11.9% WAPE** on a held-out year.

## Built on the Original Power BI Project

This repository started as a Power BI course project (May 2025): one `.pbix` report and a Vietnamese write-up, with all ETL in Power Query and all logic in DAX. The upgrade keeps that model as the base. Its code is now extracted into [`powerbi/original_model/`](powerbi/original_model/) (7 Power Query queries, 46 DAX measures, the `CustomerSegment` column) and ported to Python in [`original_model.py`](src/superstore/original_model.py), which reproduces 100% of the values stored in the `.pbix` (brand, colour, price tier, discount columns, customer segment, calendar). Everything else extends it.

| Original project (Power BI) | Upgrade |
|---|---|
| Power Query loads the Excel file; dates and labels used as typed | `clean()` fixes the errors the original load kept: 128 negative shipping durations (down to -320 days) from day/month swaps, labels in up to 845 casings, numbers stored as text, duplicates, corrupted cells. Totals move by <0.03% |
| Star schema: FactSales + DimCustomer, DimProduct, DimGeography, DimShipMode, DimOrderPriority, DimDateFull | same tables, keys and ETL columns, rebuilt from the cleaned data (`star_schema.py`) with integrity checks; adds `DimCustomer[Customer Key]` |
| `Late Shipment Rate %` (0.21%) | all 109 "late" lines were date errors; after cleaning the rate is 0%, so the KPI is dropped and replaced by shipping cost analysis |
| `Total Customers` = 17,414 Customer IDs | US IDs carry a regional digit; 15,707 real customer accounts (793 in the US) |
| `CustomerSegment` DAX rule with fixed thresholds (1 Champion out of 17,414) | ported and compared with quintile-based RFM and K-Means (notebook 12.2) |
| DAX time intelligence: Sales SPLY, YoY, YTD | the same in SQL (window functions, MoM/YoY, running totals), plus a backtested forecast |
| Overview insight: margin fluctuates by quarter (causes not tested) | tested in notebook 10.14: product mix explains little; margin moves with the effective discount (r = -0.70) |
| Discount pages: revenue and margin by discount level | discount bands within each sub-category, break-even point, fixed-effects regression |
| 16 checkable insights in the write-up (segment and category mix, Tables loss, Q4 peak, Copiers/Phones, weak Sunday/Monday, brands, colours, ...) | each re-tested in notebook 10.1: 12 hold; 4 do not ("Central region earns most", "Furniture/Corporate gets the deepest discount", "Corporate buys most often", "White ~$0.55M") |
| Product page: revenue by Brand, Color, Price Tier (parsed in Power Query) | same parsing, judged on profit (notebook 10.12): the 22 listed brands cover only 46% of revenue and colours 18%; first-word brand covers 100%. Low-price items earn the best margin (14.9%); four table makers lose money at ~30% average discount |
| DAX `New Customers Count`, `Retained Customers Count` | rebuilt in SQL (`sql/11`). Under a year filter the original measures return all active customers as "new" (7,014 in 2015 vs 4,206 really new) and non-buyers as "retained" (8,693 vs 2,808 returning), because `FirstOrderDate` keeps the date filter; corrected DAX in the Power BI guide |
| – | cohort retention, ABC, basket analysis, tests, CI, Kaggle notebook |

**Full coverage:** every step of the original runs in the notebook: all 46 DAX measures by year, and the data behind every visual on the six original pages (section 10.13). Step-by-step map: [`docs/original_coverage.md`](docs/original_coverage.md).

Detail and the refresh steps for the `.pbix`: [`docs/powerbi_guide.md`](docs/powerbi_guide.md). Reconciliation numbers: `reports/metrics/original_vs_upgraded.json`.

## Business Problem

Leadership wants to know whether growth is profitable and repeatable. The project answers nine questions:

| # | Question | Short answer |
|---|---|---|
| Q1 | Which markets generate the highest revenue? | Asia Pacific (32% of revenue), but at the lowest margin (10.0%) |
| Q2 | Which products sell well but earn little? | Tables: $757K revenue, -$64K profit; Chairs and Machines earn below 10% |
| Q3 | How do discounts relate to profitability? | Margin falls from 25.3% (no discount) to negative above 20% discount |
| Q4 | Which customers are most valuable? | Champions: 8.7% of accounts, 29% of revenue |
| Q5 | Which regions deserve investment? | Europe and USCA convert sales to profit best; APAC needs a discount review first |
| Q6 | What causes financial losses? | Deep discounts; 31 countries with ~49% average discount are loss-making |
| Q7 | How can retention improve? | Only 19% of accounts place a second order within 365 days |
| Q8 | How does shipping vary across markets? | Lead time is fixed by ship mode (markets differ by <0.1 day); cost is the lever |
| Q9 | What revenue should be planned? | Seasonal naive + growth: 11.9% WAPE on 2015 vs 20.8% for seasonal naive |

## Key Findings

1. **Flat margin despite fast growth.** Margin stayed at 11.0-12.0% every year while orders doubled (4,515 to 8,857).
2. **Discounts drive losses.** Undiscounted lines earn 25.3%; 21-30% discount lines earn -5.5%; above 50%, -111%. The pattern holds inside every sub-category and in a regression with sub-category and market fixed effects (-18.6 margin points per +10 points of discount, 95% CI -18.8 to -18.4). This is an association, not a measured causal effect.
3. **Tables lose money only when discounted.** -8.5% margin overall at a 29% average discount, but 23% margin at full price.
4. **Asia Pacific is large but inefficient** (10.0% margin, 18% average discount) while Europe earns 13.7% with a 9% average discount.
5. **One-time customers dominate.** 70% of accounts ordered once; At Risk accounts hold 23% of historical revenue.
6. **Concentration.** The top 20% of customers produce 66% of revenue; 1,066 class-A products (28%) produce 80%.
7. **No cross-sell signal** at sub-category level: the strongest rule has a lift of 1.05.

![Discount impact](reports/figures/05_discount_impact.png)

## Dataset and Data Source

| | |
|---|---|
| Source | Global Superstore 2016 (Tableau sample data), "with errors" edition for data-cleaning practice |
| File | `data/raw/global_superstore_2016_with_errors.xlsx` (8 MB, included) |
| Size | 51,802 raw rows × 24 columns → 51,290 clean order lines, 25,728 orders, 15,707 customer accounts, 3,788 products, 165 countries |
| Period | 2012-01-01 to 2015-12-31 |
| Sample | `data/sample/superstore_sample.csv` (5,000 raw rows) for quick pipeline tests |

Quality problems found and fixed (full log in `reports/metrics/data_quality.json`): 10,623 cells with extra whitespace, labels written in up to 845 casings, 5,187 numbers stored as text (`"$31.10"`, `"20%"`, `"3 value"`), 512 duplicated rows, 115 order dates and 122 ship dates with day and month swapped, and 10 corrupted numeric cells (e.g. Sales of $7.8 trillion). The order-date fix is verified independently: the last five digits of each Order ID encode the order date as an Excel serial number.

**Caveat:** this is a synthetic teaching dataset. Methods transfer to real data; effect sizes do not. See [Limitations](#limitations).

## Technology Stack

Python 3.10+ · pandas · NumPy · DuckDB (SQL) · scikit-learn (K-Means, PCA, silhouette) · statsmodels (OLS with fixed effects, Holt-Winters) · Matplotlib / Seaborn / Plotly · pytest · nbformat / nbclient · GitHub Actions · Power BI (optional, for the dashboard)

## Project Architecture

```mermaid
flowchart LR
    A[Raw workbook<br/>51,802 rows with errors] --> B[clean&#40;&#41;<br/>logged fixes + validate&#40;&#41;]
    B --> C[Feature engineering<br/>Customer Key, margins, bands]
    C --> D[EDA<br/>pandas + Matplotlib]
    C --> E[DuckDB<br/>11 SQL files]
    C --> F[RFM + K-Means<br/>cohorts, ABC, basket]
    C --> G[Forecast<br/>rolling-origin backtest]
    C --> H[Original Power BI model<br/>ported to Python, CSVs]
    D & E & F & G --> I[outputs/: figures, tables,<br/>key_metrics.json]
    H --> J[Power BI dashboard]
```

## Methodology

Details and the reasoning behind each choice are in [`docs/methodology.md`](docs/methodology.md).

* **Cleaning:** rule-based, logged and validated; duplicates removed only after proving they are identical; corrupted cells rebuilt from the same product's median unit price.
* **Customer identity:** a `Customer Key` taken from the Order ID removes the US regional digit in `Customer ID` (793 US customers, matching the known US Superstore count).
* **RFM:** quintile scores for Recency and Monetary, fixed bins for Frequency (most accounts have one order), six rule-based segments.
* **K-Means:** log-transformed and standardised R/F/M; k chosen by silhouette within k = 3..6 (k = 3, silhouette 0.35); compared to RFM with the Adjusted Rand Index (0.49).
* **Discount sensitivity:** margin by sub-category × discount band, break-even band, OLS with sub-category and market fixed effects and HC1 errors.
* **Forecasting:** five transparent models, rolling origin (1-3 months ahead), model selected on 2014 and reported on untouched 2015 (WAPE).

## Exploratory Data Analysis

| | |
|---|---|
| ![Yearly](reports/figures/01_yearly_revenue_profit.png) | ![Monthly](reports/figures/02_monthly_trend.png) |
| ![Markets](reports/figures/03_market_performance.png) | ![Sub-categories](reports/figures/04_subcategory_profit.png) |

## Visualization Gallery

| | |
|---|---|
| ![Discount heatmap](reports/figures/16_discount_heatmap.png) | ![RFM segments](reports/figures/11_rfm_segments.png) |
| ![Clusters](reports/figures/13_kmeans_pca.png) | ![RFM vs K-Means](reports/figures/14_rfm_vs_kmeans.png) |
| ![Quarterly cohorts](reports/figures/15_cohort_retention_quarterly.png) | ![Pareto](reports/figures/08_pareto.png) |

All 22 figures are in [`reports/figures/`](reports/figures/).

## SQL Analysis

Ten reusable queries in [`sql/`](sql/) run against a DuckDB table `sales` (one row per order line). Results are saved in `reports/metrics/sql_*.csv`.

| File | Technique |
|---|---|
| `01_yearly_kpis.sql` | CTE, `LAG` year-over-year growth |
| `02_market_ranking.sql` | revenue share with `SUM() OVER ()`, `RANK` |
| `03_monthly_trend.sql` | running total per year, 3-month moving average, MoM and YoY growth |
| `04_top_products_by_category.sql` | `ROW_NUMBER` top-N per group |
| `05_subcategory_profitability.sql` | `DENSE_RANK` by revenue vs by margin |
| `06_discount_bands.sql` | `CASE` banding, loss-line share |
| `07_customer_lifetime_value.sql` | lifetime revenue/profit, tenure, `PERCENT_RANK` within market |
| `08_cohort_retention.sql` | yearly acquisition cohorts and retention rates |
| `09_shipping_performance.sql` | order-level lead time, `QUANTILE_CONT`, cost-to-revenue |
| `10_repeat_purchase_by_segment.sql` | repeat-purchase rate by market and segment |

## Model Performance

**Customer segmentation** (15,707 accounts)

| K-Means cluster (k = 3, silhouette 0.35) | Customers | Revenue share | Profit share |
|---|---|---|---|
| Active high-spend repeat buyers | 3,465 | 56% | 62% |
| Active mid-spend one-off buyers | 7,238 | 24% | 20% |
| Lapsed mid-spend one-off buyers | 5,004 | 20% | 18% |

**Revenue forecast** (rolling origin, 1-3 months ahead, WAPE)

| Model | 2014 (selection) | 2015 (test) |
|---|---|---|
| **Seasonal naive + growth** (selected) | **10.7%** | **11.9%** |
| Log-linear trend + month | 13.2% | 6.4% |
| Holt-Winters (damped, multiplicative) | 15.7% | 10.1% |
| Seasonal naive | 20.6% | 20.8% |
| Naive (last month) | 26.3% | 26.2% |

The log-linear model scores better on 2015, but choosing it after seeing 2015 would be selection on the test set; the reported 11.9% comes from the model chosen before 2015 was looked at.

![Forecast](reports/figures/17_forecast.png)

## Business Recommendations

Each recommendation is backed by a result above; the notebook lists the assumption and limitation of each. No revenue uplift is claimed, because observational data cannot predict how customers would react.

1. **Cap standard discounts at 20%** (lower for Supplies, which loses money from 11-20%), with approval above that. Validate with a staggered roll-out in one market.
2. **Review Asia Pacific and country-level discount rules** before investing further there; 31 loss-making countries average a 49% discount versus 1.4% for profitable ones.
3. **Second-purchase and win-back programmes**: target the first 90 days after a first order and the At Risk segment; measure against a holdout group.
4. **Inventory:** protect availability of class-A products and re-price the 222 loss-making class-A items before pruning the long tail.
5. **Portfolio:** keep Tables but stop deep-discounting them; promote high-margin Copiers, Accessories and Paper.
6. **Shipping:** reserve Same Day and First Class (about 17% of order revenue in shipping cost vs 8% for Standard Class) for orders whose margin covers it.
7. **Planning:** use the seasonal forecast as the Q4 baseline (Q4 = 34% of annual revenue).

## Power BI

The original Power BI report (8 pages, ~100 visuals: overview, product, shipment and customer analysis) is kept in [`powerbi/`](powerbi/) with its Vietnamese write-up in [`docs/powerbi_report_vi.md`](docs/powerbi_report_vi.md). Its Power Query and DAX code is in [`powerbi/original_model/`](powerbi/original_model/) (re-extract with `python scripts/extract_pbix_model.py`, which needs `pip install pbixray`). The notebook rebuilds the same seven tables from the cleaned data and exports them to `outputs/powerbi/`, so the report can be refreshed without changing its measures. See [`docs/powerbi_guide.md`](docs/powerbi_guide.md). Power BI is not required to run the analysis.

## Repository Structure

```
├── README.md
├── CHANGELOG.md
├── requirements.txt
├── data/
│   ├── README.md
│   ├── raw/global_superstore_2016_with_errors.xlsx
│   └── sample/superstore_sample.csv
├── notebooks/00_complete_analysis.ipynb      # self-contained, Kaggle-ready, executed
├── src/superstore/                            # tested helper modules (copied into the notebook)
│   ├── paths.py  cleaning.py  features.py  sql_runner.py
│   ├── segmentation.py  advanced.py  forecasting.py  viz.py
│   ├── original_model.py                      # port of the original Power Query + DAX
│   ├── original_report.py                     # original measures and report pages, recomputed
│   └── star_schema.py                         # original model rebuilt from cleaned data
├── sql/                                       # 11 reusable DuckDB queries
├── scripts/
│   ├── build_notebook.py  notebook_content.py # assemble the notebook from src/ and sql/
│   ├── run_notebook.py                        # execute it from a clean kernel
│   └── extract_pbix_model.py                  # extract and check the original .pbix code
├── tests/                                     # 81 pytest tests
├── reports/
│   ├── figures/          # 22 PNG charts
│   ├── metrics/          # key_metrics.json, SQL results, model tables
│   ├── executive_summary.md
│   └── audit_report.md   # before/after project assessment
├── docs/
│   ├── methodology.md  data_dictionary.md  kaggle_guide.md  powerbi_guide.md
│   ├── interview_guide_vi.md                 # Vietnamese interview preparation
│   ├── original_coverage.md                  # every original step -> where it runs now
│   └── powerbi_report_vi.md                  # original Power BI write-up
├── powerbi/
│   ├── 22024528_NguyenDucHuy_GK.pbix          # original report
│   └── original_model/                        # its Power Query (.pq) and DAX, extracted
└── .github/workflows/ci.yml
```

## How to Run on Kaggle

1. Create a Kaggle dataset from `data/raw/global_superstore_2016_with_errors.xlsx` (and optionally `data/sample/superstore_sample.csv`).
2. Upload `notebooks/00_complete_analysis.ipynb` as a new notebook and attach the dataset.
3. **Run All** (verified on CPU, ~90 s including Kaggle's start-up). The notebook finds the file under `/kaggle/input/` and writes figures, tables and Power BI CSVs to `/kaggle/working/outputs/`. Internet is only needed to display the interactive Plotly map.

Step-by-step notes: [`docs/kaggle_guide.md`](docs/kaggle_guide.md).

## How to Run Locally

```bash
git clone https://github.com/huynd2174/Global-Superstore-Analysis.git
cd Global-Superstore-Analysis
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/run_notebook.py            # full data, ~20 s; or open the notebook and Run All
python scripts/run_notebook.py --quick    # 5,000-row sample, writes to outputs/
pytest -q                                 # 81 tests
```

After editing anything in `src/superstore/` or `sql/`, run `python scripts/build_notebook.py` to refresh the notebook copy (a test fails otherwise).

## Limitations

* Synthetic data: customer names repeat across countries, shipping time is a fixed function of ship mode, and profit appears to be generated from the discount.
* A customer is an account in one country; people cannot be followed across countries.
* Discount findings are observational; fixed effects reduce but do not remove confounding.
* No cost-of-goods, inventory, marketing or promised-delivery data.
* 48 monthly observations limit forecasting complexity and the reliability of the 80% range.
* The original model's base query `SalesData` (Excel import) is not stored in the .pbix, so its exact cleaning steps are unknown; the reconciliation compares the data it loaded. The original README's "25,273 orders" is likely a typo: the model holds 25,723.

## Future Improvements

* Controlled discount-cap experiment and price elasticity per sub-category.
* Probabilistic CLV (BG/NBD + Gamma-Gamma) for repeat customers.
* Hierarchical forecasts by market and category.
* dbt models and data tests on a warehouse for the SQL layer.
* Publish the notebook on Kaggle.

## References

* Hyndman & Athanasopoulos, *Forecasting: Principles and Practice*, 3rd ed., 2021.
* Fader, Hardie & Lee, "RFM and CLV: Using Iso-Value Curves for Customer Base Analysis", *JMR*, 2005.
* Rousseeuw, "Silhouettes", *J. Comput. Appl. Math.*, 1987.
* Agrawal, Imieliński & Swami, "Mining association rules between sets of items in large databases", *SIGMOD*, 1993.
* DuckDB documentation, window functions.

## Author and Contributors

**Duc Huy Nguyen** (Nguyễn Đức Huy), Information Systems (Honors), VNU University of Engineering and Technology. Original Power BI project: May 2025 (university course project). Python/SQL upgrade: December 2026.
