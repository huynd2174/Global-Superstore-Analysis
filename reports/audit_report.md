# Project Audit: Before and After the Upgrade

Audit date: 2026-12-16. Scores are a self-assessment made with the rubric requested for this portfolio review (100 points). They judge the repository as a hiring manager would see it, not the effort behind it.

## 1. Repository before the upgrade (commit `84407ef`, 2025-05-21)

| Area | Finding |
|---|---|
| Structure | 3 files at the root: `README.md` (Vietnamese), `22024528_NguyenDucHuy_GK.pbix`, `global_superstore_2016_with_errors.xlsx` |
| Source code / notebooks | no Python; all logic lives inside the .pbix: 7 Power Query queries (star schema FactSales + 6 dimensions, Brand/Color parsed from product names, price tiers, discount amount, shipping duration, late flag), 46 DAX measures (KPIs, SPLY/YoY/YTD, ranks, Top 5, new/retained customers) and a rule-based `CustomerSegment` column. Extracted to `powerbi/original_model/` during the upgrade |
| Dataset | raw "with errors" workbook (51,802 rows); no data dictionary, no description of the injected errors |
| Report | 8 pages (Overview ×3, Product, Shipment ×2, Customer ×2), ~100 visuals (99 in total) including 32 slicers, 21 cards and 11 pie/donut charts |
| README | detailed description of model, measures, visuals and insights, in Vietnamese only; no run instructions |
| Commit history | 5 commits on one day (upload + README edits) |
| Dependencies | Power BI Desktop (Windows only); nothing pinned |
| Reproducibility | the code could not be reviewed or re-run outside Power BI; the base query `SalesData` (Excel import) is not even stored in the file |
| Logic / checked against the model's own data | day/month-swapped dates were loaded as typed: 128 negative shipping durations (down to -320 days), and all 109 "late shipments" (> 7 days, `Late Shipment Rate %` 0.21%) are such errors. `Total Customers` counts 17,414 Customer IDs, but US IDs carry a regional digit (15,707 real accounts). `CustomerSegment` thresholds leave 1 Champion out of 17,414. The README lists `ProductCost` (not in the model) and 25,273 orders (the model holds 25,723, likely a typo). `Brand` and `Color` are real: parsed from product names in Power Query. Under a year filter, `New Customers Count` returns all active customers and `Retained Customers Count` returns customers who did not buy, because the `FirstOrderDate` measure keeps the date filter (2015: 7,014 "new" vs 4,206 real; 8,693 "retained" vs 2,808 returning). Of 16 checkable insights in the write-up, 12 hold and 4 do not. Brand and colour charts cover only 46% and 18% of revenue |
| Data leakage / evaluation | no models, so not applicable |
| Kaggle compatibility | none |

## 2. What changed

See `CHANGELOG.md`. In short: a tested Python/SQL pipeline, a self-contained 19-section notebook, 11 SQL files, segmentation, retention, discount and forecasting analyses, the original Power Query/DAX model extracted and ported to Python with 100% parity on the stored data, then rebuilt from cleaned data as a validated star schema, 69 tests, CI and English documentation. The Power BI file and its Vietnamese write-up are kept.

## 3. Scores

| Criterion (max) | Before | After | Evidence for the "after" score |
|---|---|---|---|
| Data Analysis (25) | 10 | 22 | logged cleaning of 7 error types with an independent date check; EDA across 10 views; discount analysis with fixed-effects regression; cohorts, Pareto/ABC, basket analysis including a reported negative result |
| Business Understanding (15) | 9 | 13 | 9 business questions answered with numbers; 7 recommendations each with evidence, assumption and limitation; no invented uplift |
| Technical Implementation (15) | 6 | 13 | modular `src/` package, DuckDB SQL with window functions, RFM + K-Means with model selection, leakage-free rolling-origin forecast |
| Data Visualization (15) | 9 | 13 | 17 annotated charts with one palette, takeaway subtitles, no dual axes; original dashboard kept |
| Reproducibility (10) | 3 | 10 | Run All in ~20 s locally and 83.4 s on Kaggle with identical metrics, path auto-detection, quick-run sample, fixed seeds, CI |
| Documentation (10) | 5 | 9 | English README, methodology, data dictionary, Kaggle and Power BI guides, Vietnamese interview guide |
| Portfolio Value (10) | 4 | 8 | end-to-end analyst workflow (SQL + Python + BI) with verifiable results; limited by the widely used synthetic dataset |
| **Total (100)** | **46** | **88** | |

## 4. Test status

| Item | Status |
|---|---|
| `notebooks/00_complete_analysis.ipynb`, full dataset | Tested locally with full dataset (clean kernel, nbclient) |
| Same notebook, 5,000-row sample | Tested locally with sample data |
| Unit and integration tests | 69 passed locally (`pytest -q`) |
| Compatibility | Tested locally with full dataset on two stacks: Python 3.13 with pandas 3.1 / scikit-learn 1.10 / DuckDB 2.0 / statsmodels 0.15, and pandas 2.2 / scikit-learn 1.5 / DuckDB 1.1 / statsmodels 0.14 / SciPy 1.14 (closer to Kaggle's image). All 56 tests passed (before the original-model port; 69 now on the main stack) and `key_metrics.json` is identical on both |
| Kaggle | Current notebook tested on Kaggle: private Save & Run All in 83.4 s (previous version: 88.8 s), CPU, latest container image (Python 3.13), 16 Dec 2026; logged metrics identical to the local run |
| GitHub Actions workflow | Static validation only until the branch is pushed |

## 5. Remaining gaps

* Make the Kaggle notebook public and add its link (owner's decision).
* The .pbix still reads the raw workbook; switching it to the star-schema CSVs needs Power BI Desktop.
* The dataset is synthetic; a project on real retail data would raise Portfolio Value further.
