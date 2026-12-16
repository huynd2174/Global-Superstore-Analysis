"""Locate the dataset and output folders on Kaggle or on a local machine.

Resolution order for the raw data file:
  1. The SUPERSTORE_DATA environment variable (a file path).
  2. Any matching file under /kaggle/input/ (an attached Kaggle dataset).
  3. data/raw/ and data/sample/ inside the repository, searched upwards from
     the current working directory.
"""

import os
from pathlib import Path

RAW_PATTERNS = ("global_superstore*.xlsx", "global_superstore*.csv", "*superstore*.xlsx", "*superstore*.csv")
SAMPLE_NAME = "superstore_sample.csv"
KAGGLE_INPUT = Path("/kaggle/input")
KAGGLE_WORKING = Path("/kaggle/working")


def is_kaggle() -> bool:
    return KAGGLE_INPUT.exists()


def find_repo_root(start: Path | None = None) -> Path | None:
    """Walk up from `start` until a folder containing data/raw or sql/ is found."""
    here = (start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        if (folder / "data" / "raw").is_dir() or (folder / "sql").is_dir():
            return folder
    return None


def find_raw_data(quick_run: bool = False) -> Path:
    """Return the path of the raw workbook, or of the bundled sample when quick_run is set."""
    env = os.environ.get("SUPERSTORE_DATA")
    if env:
        path = Path(env)
        if not path.exists():
            raise FileNotFoundError(f"SUPERSTORE_DATA points to a missing file: {path}")
        return path

    root = find_repo_root()
    if quick_run:
        candidates = []
        if root is not None:
            candidates.append(root / "data" / "sample" / SAMPLE_NAME)
        if KAGGLE_INPUT.exists():
            candidates += sorted(KAGGLE_INPUT.rglob(SAMPLE_NAME))
        for path in candidates:
            if path.exists():
                return path
        raise FileNotFoundError(f"QUICK_RUN is on but {SAMPLE_NAME} was not found.")

    search_dirs = []
    if KAGGLE_INPUT.exists():
        search_dirs.append(KAGGLE_INPUT)
    if root is not None:
        search_dirs.append(root / "data" / "raw")
    for folder in search_dirs:
        for pattern in RAW_PATTERNS:
            matches = sorted(p for p in folder.rglob(pattern) if p.name != SAMPLE_NAME)
            if matches:
                return matches[0]
    raise FileNotFoundError(
        "Global Superstore data not found. Attach the dataset on Kaggle, place the workbook "
        "in data/raw/, or set the SUPERSTORE_DATA environment variable."
    )


def output_dir() -> Path:
    """/kaggle/working/outputs on Kaggle, otherwise <repo>/outputs (or ./outputs)."""
    if KAGGLE_WORKING.exists():
        base = KAGGLE_WORKING
    else:
        base = find_repo_root() or Path.cwd()
    out = base / "outputs"
    for sub in ("figures", "tables", "powerbi"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    return out
