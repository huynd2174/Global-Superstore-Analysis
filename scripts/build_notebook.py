"""Assemble notebooks/00_complete_analysis.ipynb.

The notebook must run on Kaggle without the repository, so the helper modules in
src/superstore/ and the queries in sql/ are copied into it. This script is the
only place that copy happens, which keeps the notebook and src/ identical
(tests/test_notebook.py checks it).

    python scripts/build_notebook.py
"""

from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
MODULES = ["paths", "cleaning", "features", "sql_runner", "segmentation", "advanced",
           "forecasting", "original_model", "original_report", "star_schema", "viz"]
NOTEBOOK = ROOT / "notebooks" / "00_complete_analysis.ipynb"
HELPER_TAG = "helper-module"


def module_cell(name: str) -> nbf.NotebookNode:
    source = (ROOT / "src" / "superstore" / f"{name}.py").read_text(encoding="utf-8").rstrip()
    cell = nbf.v4.new_code_cell(f"# ---- src/superstore/{name}.py (copied by scripts/build_notebook.py) ----\n{source}")
    cell.metadata["tags"] = [HELPER_TAG]
    cell.metadata["module"] = name
    return cell


def sql_cell() -> nbf.NotebookNode:
    lines = ["# ---- sql/*.sql (copied by scripts/build_notebook.py) ----", "SQL_QUERIES = {"]
    for path in sorted((ROOT / "sql").glob("*.sql")):
        text = path.read_text(encoding="utf-8").rstrip()
        lines.append(f'    "{path.stem}": """\n{text}\n""",')
    lines.append("}")
    cell = nbf.v4.new_code_cell("\n".join(lines))
    cell.metadata["tags"] = [HELPER_TAG]
    cell.metadata["module"] = "sql"
    return cell


def build(cells_spec) -> nbf.NotebookNode:
    nb = nbf.v4.new_notebook()
    cells = []
    for kind, text in cells_spec:
        if kind == "md":
            cells.append(nbf.v4.new_markdown_cell(text.strip("\n")))
        elif kind == "code":
            cells.append(nbf.v4.new_code_cell(text.strip("\n")))
        elif kind == "modules":
            cells.extend(module_cell(m) for m in MODULES)
            cells.append(sql_cell())
    nb.cells = cells
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    nb.metadata["language_info"] = {"name": "python"}
    return nb


def main():
    from notebook_content import CELLS  # noqa: E402  (scripts/notebook_content.py)

    nb = build(CELLS)
    nbf.validate(nb)
    NOTEBOOK.parent.mkdir(exist_ok=True)
    nbf.write(nb, NOTEBOOK)
    print(f"wrote {NOTEBOOK.relative_to(ROOT)} with {len(nb.cells)} cells")


if __name__ == "__main__":
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
