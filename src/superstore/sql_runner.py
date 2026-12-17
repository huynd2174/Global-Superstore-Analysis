"""Run the reusable SQL files in sql/ against the cleaned data with DuckDB."""

import re
from pathlib import Path

import duckdb
import pandas as pd

SQL_COLUMNS = {
    "Row ID": "row_id", "Order ID": "order_id", "Order Date": "order_date", "Ship Date": "ship_date",
    "Ship Mode": "ship_mode", "Customer Key": "customer_key", "Customer ID": "customer_id",
    "Customer Name": "customer_name", "Segment": "segment", "City": "city", "State": "state",
    "Country": "country", "Region": "region", "Market": "market", "Product ID": "product_id",
    "Category": "category", "Sub-Category": "sub_category", "Product Name": "product_name",
    "Sales": "sales", "Quantity": "quantity", "Discount": "discount", "Profit": "profit",
    "Shipping Cost": "shipping_cost", "Order Priority": "order_priority",
    "Order Year": "order_year", "Shipping Days": "shipping_days",
}


def to_sql_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Snake-case copy of the line-item table with the columns the SQL files use."""
    cols = [c for c in SQL_COLUMNS if c in df.columns]
    return df[cols].rename(columns=SQL_COLUMNS)


def connect(df: pd.DataFrame) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(database=":memory:")
    con.register("sales_view", to_sql_frame(df))
    con.execute("CREATE TABLE sales AS SELECT * FROM sales_view")
    con.unregister("sales_view")
    return con


def load_queries(sql_dir) -> dict[str, str]:
    """{'01_yearly_kpis': 'WITH ...', ...} for every .sql file, in file-name order."""
    return {p.stem: p.read_text(encoding="utf-8") for p in sorted(Path(sql_dir).glob("*.sql"))}


def describe(query: str) -> str:
    """First comment block of a query, used as its caption."""
    lines = []
    for line in query.splitlines():
        if not line.startswith("--"):
            break
        lines.append(line.lstrip("- ").strip())
    return " ".join(lines)


def run_query(con: duckdb.DuckDBPyConnection, query: str) -> pd.DataFrame:
    return con.execute(query).df()


def run_all(con, queries: dict[str, str]) -> dict[str, pd.DataFrame]:
    return {name: run_query(con, q) for name, q in queries.items()}


def uses_window_function(query: str) -> bool:
    return re.search(r"\bOVER\s*\(", query, flags=re.I) is not None
