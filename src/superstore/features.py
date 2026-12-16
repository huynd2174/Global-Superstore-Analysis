"""Derived columns used throughout the analysis."""

import numpy as np
import pandas as pd

DISCOUNT_BINS = [-0.001, 0.0, 0.1, 0.2, 0.3, 0.5, 1.0]
DISCOUNT_LABELS = ["0%", "1-10%", "11-20%", "21-30%", "31-50%", ">50%"]


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["Order Year"] = out["Order Date"].dt.year
    out["Order Month"] = out["Order Date"].dt.to_period("M").dt.to_timestamp()
    out["Order Quarter"] = out["Order Date"].dt.to_period("Q").astype(str)
    out["Weekday"] = out["Order Date"].dt.day_name()
    out["Shipping Days"] = (out["Ship Date"] - out["Order Date"]).dt.days
    out["Gross Sales"] = out["Sales"] / (1 - out["Discount"])          # list price before discount
    out["Discount Amount"] = out["Gross Sales"] - out["Sales"]
    out["Profit Margin"] = out["Profit"] / out["Sales"]
    out["Is Loss"] = out["Profit"] < 0
    out["Discount Band"] = pd.cut(out["Discount"], DISCOUNT_BINS, labels=DISCOUNT_LABELS)
    out["Unit Price"] = out["Gross Sales"] / out["Quantity"]
    return out


def order_table(df: pd.DataFrame) -> pd.DataFrame:
    """One row per order (orders contain on average about two line items)."""
    return (
        df.groupby("Order ID")
        .agg(
            customer_key=("Customer Key", "first"),
            order_date=("Order Date", "first"),
            market=("Market", "first"),
            segment=("Segment", "first"),
            priority=("Order Priority", "first"),
            ship_mode=("Ship Mode", "first"),
            shipping_days=("Shipping Days", "max"),
            lines=("Row ID", "size"),
            sales=("Sales", "sum"),
            profit=("Profit", "sum"),
            shipping_cost=("Shipping Cost", "sum"),
        )
        .reset_index()
    )


def safe_ratio(numerator, denominator):
    return np.where(denominator == 0, np.nan, numerator / denominator)
