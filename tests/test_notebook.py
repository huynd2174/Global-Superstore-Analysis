"""Structure of the complete notebook and consistency with src/ and reported metrics."""

import json
import sys
from pathlib import Path

import nbformat
import pytest

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks" / "00_complete_analysis.ipynb"
METRICS = ROOT / "reports" / "metrics" / "key_metrics.json"
SECTIONS = ["Project Overview", "Business Context", "Research Questions", "Dataset Description", "Environment Setup",
            "Data Loading", "Data Quality Assessment", "Data Cleaning", "Feature Engineering",
            "Exploratory Data Analysis", "SQL Analysis", "Advanced Analytics", "Modeling", "Model Evaluation",
            "Key Findings", "Business Recommendations", "Limitations", "Future Improvements", "References"]


@pytest.fixture(scope="module")
def nb():
    return nbformat.read(NOTEBOOK, as_version=4)


def test_notebook_is_valid(nb):
    nbformat.validate(nb)


def test_all_sections_present_in_order(nb):
    headings = [line for c in nb.cells if c.cell_type == "markdown" for line in c.source.splitlines() if line.startswith("## ")]
    positions = [next(i for i, h in enumerate(headings) if s in h) for s in SECTIONS]
    assert positions == sorted(positions)


def test_helper_cells_match_src(nb):
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_notebook

    helpers = {c.metadata.get("module"): c.source for c in nb.cells if "helper-module" in c.metadata.get("tags", [])}
    for name in build_notebook.MODULES:
        assert helpers[name] == build_notebook.module_cell(name).source, f"{name}.py changed: rerun scripts/build_notebook.py"
    assert helpers["sql"] == build_notebook.sql_cell().source


def test_no_absolute_local_paths_or_secrets(nb):
    text = "\n".join(c.source for c in nb.cells)
    for pattern in ("C:\\\\", "/Users/", "/home/", "api_key", "API_KEY", "token="):
        assert pattern not in text


def test_executed_notebook_has_no_errors(nb):
    for cell in nb.cells:
        for out in cell.get("outputs", []):
            assert out.get("output_type") != "error"


@pytest.mark.skipif(not METRICS.exists(), reason="run the notebook on the full dataset first")
def test_headline_numbers_quoted_in_readme_match_metrics():
    m = json.loads(METRICS.read_text())
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert m["data_quality"]["clean_rows"] == 51290
    checks = {
        f"{m['kpi']['revenue_cagr_2012_2015']:.1%}": "CAGR",
        f"{m['forecast']['wape_test']:.1%}": "forecast WAPE",
        f"{m['losses']['loss_share_from_high_discount']:.0%}": "loss share",
        f"{m['kmeans']['silhouette']:.2f}": "silhouette",
    }
    for text, label in checks.items():
        assert text in readme, f"README does not quote the current {label} ({text})"
