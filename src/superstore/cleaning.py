"""Load and clean the Global Superstore 2016 workbook ("with errors" edition).

The raw file contains deliberately injected quality problems. Each fix below is
logged so the notebook can print a data quality report:

* extra whitespace in IDs and names
* inconsistent casing of categorical labels ("sAMe dAY", "BAHRAIN")
* numbers stored as text ("$31.10", "20%", "3 value")
* duplicated rows (same Row ID, identical content after normalisation)
* order / ship dates with day and month swapped
* a handful of corrupted numeric cells (e.g. Sales of 7.8e12)
"""

import numpy as np
import pandas as pd

NUMERIC_COLS = ["Sales", "Quantity", "Discount", "Profit", "Shipping Cost"]
LABEL_COLS = ["Ship Mode", "Segment", "Region", "Market", "Category", "Sub-Category",
              "Country", "State", "City", "Order Priority"]
DATE_COLS = ["Order Date", "Ship Date"]
# Values outside these limits cannot be real line items: they are corrupted cells.
PLAUSIBLE_RANGE = {"Sales": (0.1, 25_000), "Quantity": (1, 100), "Profit": (-10_000, 10_000)}
MAX_SHIPPING_DAYS = 7
EXCEL_EPOCH = pd.Timestamp("1899-12-30")


def load_raw(path) -> pd.DataFrame:
    """Read the workbook or a CSV extract with the same columns."""
    path = str(path)
    if path.lower().endswith((".xlsx", ".xls")):
        df = pd.read_excel(path)
    else:
        df = pd.read_csv(path, dtype={"Postal Code": "float64"}, keep_default_na=True)
    for col in DATE_COLS:
        if not pd.api.types.is_datetime64_any_dtype(df[col]):
            df[col] = pd.to_datetime(df[col], errors="coerce")
    return df


def parse_number(value) -> float:
    """'$31.10' -> 31.1, '$-5.20' -> -5.2, '20%' -> 0.2, '3 value' -> 3.0."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return np.nan
    if isinstance(value, (int, float, np.number)):
        return float(value)
    text = str(value).strip()
    scale = 0.01 if text.endswith("%") else 1.0
    text = text.replace("$", "").replace("%", "").replace(",", "").replace("value", "").strip()
    try:
        return float(text) * scale
    except ValueError:
        return np.nan


def canonical_label(series: pd.Series) -> pd.Series:
    """Map every casing variant of a label to one spelling.

    Prefer the most frequent mixed-case spelling ("Same Day"); if a label only
    occurs in upper or lower case in several variants ("BAHRAIN"/"bahrain"),
    title-case it. A label with a single spelling ("LATAM") is left unchanged.
    """
    key = series.str.lower()

    def pick(variants: pd.Series) -> str:
        counts = variants.value_counts()
        if len(counts) == 1:                      # only one spelling: keep it ("LATAM")
            return counts.index[0]
        mixed = [v for v in counts.index if v != v.upper() and v != v.lower()]
        if mixed:
            return mixed[0]
        top = counts.index[0]
        return top if len(top) <= 4 else top.title()

    best = series.groupby(key).agg(pick)
    return key.map(best)


def swap_day_month(dates: pd.Series) -> pd.Series:
    parts = pd.DataFrame({"year": dates.dt.year, "month": dates.dt.day, "day": dates.dt.month})
    return pd.to_datetime(parts, errors="coerce")


def clean(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Return the cleaned line-item table and a dict describing every fix applied."""
    df = raw.copy()
    log = {"raw_rows": int(len(df)), "raw_columns": int(df.shape[1])}

    # 1. whitespace in every text column
    text_cols = [c for c in df.columns if c not in NUMERIC_COLS + DATE_COLS
                 and (pd.api.types.is_string_dtype(df[c]) or df[c].dtype == object)]
    before = df[text_cols].copy()
    df[text_cols] = df[text_cols].apply(lambda s: s.str.replace(r"\s+", " ", regex=True).str.strip())
    log["cells_with_extra_whitespace"] = int(((before != df[text_cols]) & before.notna()).sum().sum())

    # 2. casing of categorical labels
    labels = [c for c in LABEL_COLS if c in df.columns]
    before = df[labels].copy()
    df[labels] = df[labels].apply(canonical_label)
    log["label_cells_with_inconsistent_case"] = int((before != df[labels]).sum().sum())

    # 3. numbers stored as text
    log["numeric_cells_stored_as_text"] = int(sum(df[c].map(lambda v: isinstance(v, str)).sum()
                                                  for c in NUMERIC_COLS))
    for col in NUMERIC_COLS:
        df[col] = df[col].map(parse_number).astype(float)
    df["Discount"] = df["Discount"].round(3)          # 0.35000000000000003 -> 0.35

    # 4. duplicates: same Row ID. After steps 1-3 these rows are identical copies.
    log["duplicate_rows_exact_after_normalisation"] = int(df.duplicated().sum())
    n = len(df)
    df = df.drop_duplicates(subset="Row ID").sort_values("Row ID").reset_index(drop=True)
    log["duplicate_rows_removed"] = int(n - len(df))

    # 5. order dates: the last five digits of the Order ID are the order date as an
    #    Excel serial number, which gives an independent check of the Order Date column.
    serial = pd.to_numeric(df["Order ID"].str.extract(r"(\d{5})$")[0], errors="coerce")
    encoded = EXCEL_EPOCH + pd.to_timedelta(serial, unit="D")
    has_code = serial.notna()
    mismatch = has_code & (df["Order Date"] != encoded)
    explained = swap_day_month(df.loc[mismatch, "Order Date"]) == encoded[mismatch]
    log["order_dates_not_matching_order_id"] = int(mismatch.sum())
    log["order_dates_explained_by_day_month_swap"] = int(explained.sum())
    df.loc[has_code, "Order Date"] = encoded[has_code]

    # 6. ship dates: a shipping lag outside 0..7 days is a day/month swap
    lag = (df["Ship Date"] - df["Order Date"]).dt.days
    bad = ~lag.between(0, MAX_SHIPPING_DAYS)
    df.loc[bad, "Ship Date"] = swap_day_month(df.loc[bad, "Ship Date"])
    log["ship_dates_day_month_swapped"] = int(bad.sum())
    lag = (df["Ship Date"] - df["Order Date"]).dt.days
    log["ship_dates_still_invalid"] = int((~lag.between(0, MAX_SHIPPING_DAYS)).sum())

    # 7. corrupted numeric cells -> NaN, then rebuilt from the same product's other sales
    for col, (low, high) in PLAUSIBLE_RANGE.items():
        bad = df[col].notna() & ~df[col].between(low, high)
        log[f"corrupted_{col.lower()}_cells"] = int(bad.sum())
        df.loc[bad, col] = np.nan
    log["numeric_cells_imputed"] = int(df[NUMERIC_COLS].isna().sum().sum())

    df["Quantity"] = df["Quantity"].fillna(df["Quantity"].median())
    df["Discount"] = df["Discount"].fillna(0.0)
    unit_price = df["Sales"] / (df["Quantity"] * (1 - df["Discount"]))
    price = unit_price.groupby(df["Product ID"]).transform("median")
    price = price.fillna(unit_price.groupby(df["Sub-Category"]).transform("median"))
    df["Sales"] = df["Sales"].fillna(price * df["Quantity"] * (1 - df["Discount"]))
    margin = (df["Profit"] / df["Sales"]).groupby([df["Sub-Category"], df["Discount"]]).transform("median")
    df["Profit"] = df["Profit"].fillna(margin.fillna(0) * df["Sales"])
    ship_share = (df["Shipping Cost"] / df["Sales"]).groupby(df["Ship Mode"]).transform("median")
    df["Shipping Cost"] = df["Shipping Cost"].fillna(ship_share * df["Sales"])
    df["Quantity"] = df["Quantity"].round().astype(int)

    log.update(
        clean_rows=int(len(df)),
        orders=int(df["Order ID"].nunique()),
        customers=int(df["Customer ID"].nunique()),
        products=int(df["Product ID"].nunique()),
        countries=int(df["Country"].nunique()),
        first_order_date=str(df["Order Date"].min().date()),
        last_order_date=str(df["Order Date"].max().date()),
        total_sales=round(float(df["Sales"].sum()), 2),
        total_profit=round(float(df["Profit"].sum()), 2),
        missing_values_excluding_postal_code=int(df.drop(columns="Postal Code").isna().sum().sum()),
        postal_code_missing_share=round(float(df["Postal Code"].isna().mean()), 4),
    )
    return df, log


def validate(df: pd.DataFrame) -> list[str]:
    """Return a list of failed checks (empty when the clean table is consistent)."""
    problems = []
    if df["Row ID"].duplicated().any():
        problems.append("duplicate Row ID")
    if df.drop(columns="Postal Code").isna().any().any():
        problems.append("missing values outside Postal Code")
    lag = (df["Ship Date"] - df["Order Date"]).dt.days
    if not lag.between(0, MAX_SHIPPING_DAYS).all():
        problems.append("shipping lag outside 0..7 days")
    if not df["Discount"].between(0, 0.9).all():
        problems.append("discount outside 0..0.9")
    if (df["Quantity"] < 1).any():
        problems.append("quantity below 1")
    if (df["Sales"] <= 0).any():
        problems.append("non-positive sales")
    for col in ["Segment", "Category", "Ship Mode", "Market"]:
        variants = df[col].str.lower().nunique()
        if variants != df[col].nunique():
            problems.append(f"inconsistent casing in {col}")
    if df.groupby("Country")["Market"].nunique().gt(1).any():
        problems.append("country mapped to more than one market")
    if df.groupby("Order ID")["Country"].nunique().gt(1).any():
        problems.append("order shipped to more than one country")
    return problems


def add_customer_key(df: pd.DataFrame) -> pd.DataFrame:
    """Add `Customer Key`, the customer account used for all customer analytics.

    The source `Customer ID` adds a regional digit for US customers, so the same
    US customer can carry up to four IDs (11 orders even mix two IDs). The middle
    segment of the Order ID ("CA-2014-AB10015140-41954" -> "AB10015140") encodes
    customer + country without that digit. It yields 793 US customers, matching
    the well-known US Superstore customer count, and maps to exactly one country
    and one customer name.
    """
    out = df.copy()
    out["Customer Key"] = out["Order ID"].str.split("-").str[2]
    return out
