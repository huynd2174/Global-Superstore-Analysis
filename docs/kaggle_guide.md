# Running the notebook on Kaggle

These are the steps used for the private Kaggle run on 16 Dec 2026 of the previous notebook version (commit `73076f6`; the current version is not yet re-run on Kaggle) (CPU, latest container image, Save & Run All in 88.8 s, metrics identical to the local run). It uses only libraries in Kaggle's default Python image and needs no API keys or GPU.

## 1. Create the dataset

1. Kaggle → **Datasets** → **New Dataset**.
2. Upload `data/raw/global_superstore_2016_with_errors.xlsx` (and, optionally, `data/sample/superstore_sample.csv` for quick runs).
3. Give it a name, e.g. `global-superstore-2016-with-errors`, and create it (private is fine).

## 2. Create the notebook

1. Kaggle → **Code** → **New Notebook** → **File → Import Notebook** → upload `notebooks/00_complete_analysis.ipynb`.
2. **Add Input** → select the dataset from step 1. It appears under `/kaggle/input/<dataset-name>/`.
3. Accelerator: **None** (CPU is enough). Internet: optional (only needed to display the Plotly map).

## 3. Run

* **Run All**. The full-data Kaggle run took 88.8 s including start-up (about 20 s locally).
* For a pipeline check, set `QUICK_RUN = True` in Section 5 (needs `superstore_sample.csv` in the dataset).
* If the file is not found automatically, add a cell at the top: `import os; os.environ["SUPERSTORE_DATA"] = "/kaggle/input/<dataset-name>/<file>"`.

## 4. Outputs

Everything is written to `/kaggle/working/outputs/`:

| Folder | Content |
|---|---|
| `figures/` | 17 PNG charts |
| `tables/` | SQL results, RFM scores per customer, cluster profiles, model comparison, `key_metrics.json`, `data_quality.json` |
| `powerbi/` | `FactSales.csv` and five dimension tables |

Download them from the **Output** tab after a "Save Version → Save & Run All" commit.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `FileNotFoundError: Global Superstore data not found` | Attach the dataset, or set `SUPERSTORE_DATA` |
| Map cell shows nothing | Internet is off; the rest of the notebook is unaffected |
| `ModuleNotFoundError: duckdb` (older images) | `!pip install duckdb` in the first cell |
