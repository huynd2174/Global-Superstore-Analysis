"""Build a Power BI-ready star schema (one fact table, five dimensions) from the clean data."""

from pathlib import Path

import pandas as pd


def _dimension(df: pd.DataFrame, cols: list[str], key: str) -> tuple[pd.DataFrame, pd.Series]:
    dim = df[cols].drop_duplicates().sort_values(cols).reset_index(drop=True)
    dim.insert(0, key, range(1, len(dim) + 1))
    keys = df[cols].merge(dim, on=cols, how="left")[key]
    keys.index = df.index
    return dim, keys


def build_star_schema(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    d = df.copy()
    dim_customer, d["CustomerKey"] = _dimension(d, ["Customer Key", "Customer Name", "Segment"], "CustomerKey")
    dim_customer = dim_customer.rename(columns={"Customer Key": "CustomerCode"})
    dim_product, d["ProductKey"] = _dimension(d, ["Product ID", "Product Name", "Category", "Sub-Category"], "ProductKey")
    dim_geo, d["GeographyKey"] = _dimension(d, ["Market", "Region", "Country", "State", "City"], "GeographyKey")
    dim_ship, d["ShipModeKey"] = _dimension(d, ["Ship Mode"], "ShipModeKey")

    dates = pd.date_range(d["Order Date"].min(), d["Ship Date"].max(), freq="D")
    dim_date = pd.DataFrame({
        "DateKey": dates.strftime("%Y%m%d").astype(int),
        "Date": dates,
        "Year": dates.year,
        "Quarter": "Q" + dates.quarter.astype(str),
        "MonthNumber": dates.month,
        "MonthName": dates.strftime("%b"),
        "YearMonth": dates.strftime("%Y-%m"),
        "Weekday": dates.day_name(),
        "IsWeekend": dates.day_of_week >= 5,
    })

    fact = pd.DataFrame({
        "RowID": d["Row ID"],
        "OrderID": d["Order ID"],
        "OrderDateKey": d["Order Date"].dt.strftime("%Y%m%d").astype(int),
        "ShipDateKey": d["Ship Date"].dt.strftime("%Y%m%d").astype(int),
        "CustomerKey": d["CustomerKey"],
        "ProductKey": d["ProductKey"],
        "GeographyKey": d["GeographyKey"],
        "ShipModeKey": d["ShipModeKey"],
        "OrderPriority": d["Order Priority"],
        "Sales": d["Sales"].round(4),
        "Quantity": d["Quantity"],
        "Discount": d["Discount"],
        "Profit": d["Profit"].round(4),
        "ShippingCost": d["Shipping Cost"].round(4),
        "ShippingDays": d["Shipping Days"],
    })
    return {"FactSales": fact, "DimCustomer": dim_customer, "DimProduct": dim_product,
            "DimGeography": dim_geo, "DimShipMode": dim_ship, "DimDate": dim_date}


def check_star_schema(tables: dict[str, pd.DataFrame]) -> list[str]:
    """Referential integrity and grain checks; returns a list of problems."""
    fact = tables["FactSales"]
    problems = []
    links = {"CustomerKey": "DimCustomer", "ProductKey": "DimProduct",
             "GeographyKey": "DimGeography", "ShipModeKey": "DimShipMode"}
    for key, dim in links.items():
        if fact[key].isna().any() or not fact[key].isin(tables[dim][key]).all():
            problems.append(f"FactSales.{key} has values missing from {dim}")
        if tables[dim][key].duplicated().any():
            problems.append(f"{dim}.{key} is not unique")
    for key in ("OrderDateKey", "ShipDateKey"):
        if not fact[key].isin(tables["DimDate"]["DateKey"]).all():
            problems.append(f"FactSales.{key} has values missing from DimDate")
    if fact["RowID"].duplicated().any():
        problems.append("FactSales grain (one row per order line) violated")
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
