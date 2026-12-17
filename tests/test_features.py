import pandas as pd
import pytest

from superstore import features


def test_gross_sales_and_discount_amount(clean_small):
    row = clean_small.iloc[0]
    assert row["Gross Sales"] * (1 - row["Discount"]) == pytest.approx(row["Sales"])
    assert row["Discount Amount"] == pytest.approx(row["Gross Sales"] - row["Sales"])


def test_discount_band_edges():
    df = pd.DataFrame({"Order Date": pd.to_datetime(["2014-01-01"] * 6), "Ship Date": pd.to_datetime(["2014-01-03"] * 6),
                       "Sales": [100.0] * 6, "Profit": [10.0] * 6, "Quantity": [1] * 6,
                       "Discount": [0.0, 0.002, 0.1, 0.2, 0.3, 0.6]})
    out = features.add_features(df)
    assert out["Discount Band"].astype(str).tolist() == ["0%", "1-10%", "1-10%", "11-20%", "21-30%", ">50%"]
    assert out["Shipping Days"].eq(2).all()


def test_order_table_has_one_row_per_order(clean_small):
    orders = features.order_table(clean_small)
    assert orders["Order ID"].is_unique
    assert orders["sales"].sum() == pytest.approx(clean_small["Sales"].sum())
