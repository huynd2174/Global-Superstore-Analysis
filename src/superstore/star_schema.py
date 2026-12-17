"""Power BI star schema: the original report's model, rebuilt from the cleaned data.

The tables, keys and ETL columns are the ones in the original .pbix
(FactSales, DimCustomer, DimProduct, DimGeography, DimShipMode,
DimOrderPriority, DimDateFull), produced by the port in ``original_model``.
What changes is the input and two additions:

* the input is the cleaned data (day/month swaps fixed, labels unified,
  corrupted numbers repaired), so ShippingDurationDays has no negative values;
* DimCustomer gets ``Customer Key`` (the person behind the region-specific
  Customer IDs) so customer counts can be made per person;
* DimCustomer keeps the original ``CustomerSegment`` rule, recomputed in Python.
"""

from pathlib import Path

import pandas as pd

try:
    from .original_model import build_original_model, customer_segment
except ImportError:  # inside the notebook the helper modules share one namespace
    pass

DIMENSION_KEYS = {
    "Customer ID": "DimCustomer",
    "Product ID": "DimProduct",
    "GeographyKey": "DimGeography",
    "OrderPriorityKey": "DimOrderPriority",
    "ShipModeKey": "DimShipMode",
}


def build_star_schema(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    tables = build_original_model(df)
    customers = tables["DimCustomer"]
    if "Customer Key" in df:
        keys = df[["Customer ID", "Customer Key"]].drop_duplicates("Customer ID")
        customers = customers.merge(keys, on="Customer ID", how="left")
    customers["CustomerSegment"] = customers["Customer ID"].map(customer_segment(df, "Customer ID"))
    tables["DimCustomer"] = customers
    return tables


def check_star_schema(tables: dict[str, pd.DataFrame]) -> list[str]:
    """Referential integrity and grain checks; returns a list of problems."""
    fact = tables["FactSales"]
    problems = []
    for key, dim in DIMENSION_KEYS.items():
        if fact[key].isna().any() or not fact[key].isin(tables[dim][key]).all():
            problems.append(f"FactSales.{key} has values missing from {dim}")
        if tables[dim][key].duplicated().any():
            problems.append(f"{dim}.{key} is not unique")
    for key in ("OrderDateKey", "ShipDateKey"):
        if not fact[key].isin(tables["DimDateFull"]["DateKey"]).all():
            problems.append(f"FactSales.{key} has values missing from DimDateFull")
    if fact["Row ID"].duplicated().any():
        problems.append("FactSales grain (one row per order line) violated")
    if (fact["ShippingDurationDays"] < 0).any():
        problems.append("FactSales.ShippingDurationDays has negative values")
    return problems


def export_star_schema(tables: dict[str, pd.DataFrame], folder) -> list[Path]:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, table in tables.items():
        path = folder / f"{name}.csv"
        table.to_csv(path, index=False)
        paths.append(path)
    return paths
