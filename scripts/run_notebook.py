"""Execute the complete notebook from a clean kernel and save it with outputs.

    python scripts/run_notebook.py                 # full dataset, saves outputs in place
    python scripts/run_notebook.py --quick         # 5,000-row sample, writes to outputs/ only
"""

import argparse
import os
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks" / "00_complete_analysis.ipynb"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true", help="run on the bundled sample")
    parser.add_argument("--timeout", type=int, default=900)
    args = parser.parse_args()
    if args.quick:
        os.environ["SUPERSTORE_QUICK_RUN"] = "1"
    nb = nbformat.read(NOTEBOOK, as_version=4)
    start = time.time()
    NotebookClient(nb, timeout=args.timeout, kernel_name="python3",
                   resources={"metadata": {"path": str(NOTEBOOK.parent)}}).execute()
    elapsed = time.time() - start
    if args.quick:
        out = ROOT / "outputs" / "00_complete_analysis.quick_run.ipynb"
        out.parent.mkdir(exist_ok=True)
        nbformat.write(nb, out)
    else:
        nbformat.write(nb, NOTEBOOK)
    print(f"Executed {NOTEBOOK.name} ({'sample' if args.quick else 'full data'}) in {elapsed:.0f}s")


if __name__ == "__main__":
    main()
