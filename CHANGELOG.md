# Changelog

## [2.0.0] - 2026-12-16 - Python/SQL analytics upgrade

### Added
- `powerbi/original_model/`: the original report's Power Query (7 queries), DAX measures (46) and `CustomerSegment` column, extracted from the .pbix by `scripts/extract_pbix_model.py`.
- `src/superstore/original_model.py`: Python port of that model (same tables, keys, columns, thresholds); 100% parity with the data stored in the .pbix (`reports/metrics/original_model_parity.json`).
- Notebook 10.13 re-runs the original report in full: all scalar DAX measures by year (`original_report.py`) and the data behind every visual on the six original pages; 10.14 splits quarterly margin into mix and rate effects. `docs/original_coverage.md` maps each original step to the notebook.
- 12 more tests (8 forecasting/discount helper tests drafted in another thread and reviewed here).
- Notebook 10.11 re-tests the 16 checkable insights of the original write-up (12 hold, 4 do not).
- Notebook 10.12 analyses the original Power Query product attributes (price tier, brand, colour) on profit; `DimProduct[BrandFromName]` added.
- Notebook 8.1 reconciles the original ETL with the cleaned data; 12.2 compares the original customer segments with RFM and K-Means.
- `notebooks/00_complete_analysis.ipynb`: self-contained, Kaggle-ready notebook (19 sections) that runs end to end with Run All, on the full workbook or a 5,000-row sample (`QUICK_RUN`).
- `src/superstore/`: tested modules for loading, cleaning with an audit log, feature engineering, DuckDB SQL, RFM and K-Means segmentation, cohort/ABC/discount/basket analysis, forecasting and the Power BI star schema.
- `sql/`: 11 reusable DuckDB queries (the 11th rebuilds the original report's customer DAX measures) (CTEs, window functions, running totals, moving averages, MoM/YoY growth, CLV, cohort retention).
- Rolling-origin revenue forecast with model selection on 2014 and a held-out 2015 test.
- Power BI star schema export with referential-integrity checks; `docs/powerbi_guide.md` with DAX measures and KPI definitions.
- Verified on Kaggle (private Save & Run All, CPU, 83.9 s for the notebook at commit 83eeef5; sections 10.13-10.14 not yet re-run on Kaggle).
- 56 pytest tests, GitHub Actions CI (tests + quick notebook run).
- Documentation: methodology, data dictionary, Kaggle guide, executive summary, audit report, Vietnamese interview guide.
- 17 report figures in `reports/figures/` and metric tables in `reports/metrics/`.

### Changed
- `star_schema.py` now rebuilds the original model's seven tables (original names and columns) from the cleaned data instead of a new schema; adds `DimCustomer[Customer Key]` and a negative-duration check.
- README rewritten in English around the business questions and verified results. The original Vietnamese Power BI write-up moved to `docs/powerbi_report_vi.md`.
- Raw workbook moved to `data/raw/`, Power BI file moved to `powerbi/` (history preserved with `git mv`).

### Fixed (data)
- Day/month-swapped order dates (115) and ship dates (122), 512 duplicate rows, 5,187 numbers stored as text, inconsistent label casing, 10 corrupted numeric cells.
- Customer identity: US `Customer ID`s carry a regional digit; analysis uses a `Customer Key` from the Order ID.

## [1.0.0] - 2025-05-21 - Power BI report
- Power BI report (8 pages) on Global Superstore with star schema, DAX measures and Vietnamese documentation.
