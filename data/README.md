# Data

| Path | Description |
|---|---|
| `raw/global_superstore_2016_with_errors.xlsx` | Global Superstore 2016 (Tableau sample data), "with errors" teaching edition. 51,802 rows × 24 columns, one row per order line, 2012-2015. Contains injected quality problems on purpose. |
| `sample/superstore_sample.csv` | 5,000 rows drawn at random (seed 42) from the raw file, errors included. Used by `QUICK_RUN` and CI. Not for business conclusions. |

Cleaned data is not stored: the notebook rebuilds it in a few seconds and exports Power BI tables to `outputs/powerbi/`.

The dataset is synthetic sample data published by Tableau for training and contains no personal data. Column definitions: [`docs/data_dictionary.md`](../docs/data_dictionary.md).

## Using another copy of the data

The loader looks, in order, at the `SUPERSTORE_DATA` environment variable, at any `*superstore*.xlsx/.csv` under `/kaggle/input/`, and at `data/raw/`. A clean (error-free) export with the same column names should also work, because each cleaning rule leaves valid values unchanged (unit-tested on synthetic clean data). Only the bundled files have been run end to end.
