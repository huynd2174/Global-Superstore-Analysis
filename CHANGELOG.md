# Changelog

## [2.0.0] - 2026-12-16 - Python/SQL analytics upgrade

### Added
- `notebooks/00_complete_analysis.ipynb`: self-contained, Kaggle-ready notebook (19 sections) that runs end to end with Run All, on the full workbook or a 5,000-row sample (`QUICK_RUN`).
- `src/superstore/`: tested modules for loading, cleaning with an audit log, feature engineering, DuckDB SQL, RFM and K-Means segmentation, cohort/ABC/discount/basket analysis, forecasting and the Power BI star schema.
- `sql/`: 10 reusable DuckDB queries (CTEs, window functions, running totals, moving averages, MoM/YoY growth, CLV, cohort retention).
- Rolling-origin revenue forecast with model selection on 2014 and a held-out 2015 test.
- Power BI star schema export with referential-integrity checks; `docs/powerbi_guide.md` with DAX measures and KPI definitions.
- Verified on Kaggle (private run, CPU, 88.8 s).
- 56 pytest tests, GitHub Actions CI (tests + quick notebook run).
- Documentation: methodology, data dictionary, Kaggle guide, executive summary, audit report, Vietnamese interview guide.
- 17 report figures in `reports/figures/` and metric tables in `reports/metrics/`.

### Changed
- README rewritten in English around the business questions and verified results. The original Vietnamese Power BI write-up moved to `docs/powerbi_report_vi.md`.
- Raw workbook moved to `data/raw/`, Power BI file moved to `powerbi/` (history preserved with `git mv`).

### Fixed (data)
- Day/month-swapped order dates (115) and ship dates (122), 512 duplicate rows, 5,187 numbers stored as text, inconsistent label casing, 10 corrupted numeric cells.
- Customer identity: US `Customer ID`s carry a regional digit; analysis uses a `Customer Key` from the Order ID.

## [1.0.0] - 2025-05-21 - Power BI report
- Power BI report (8 pages) on Global Superstore with star schema, DAX measures and Vietnamese documentation.
