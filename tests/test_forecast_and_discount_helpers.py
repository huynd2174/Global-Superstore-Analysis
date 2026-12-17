import numpy as np
import pandas as pd
import pytest

from superstore import forecasting as fc
from superstore.advanced import breakeven_discount, repeat_rate_within
from superstore.features import safe_ratio, DISCOUNT_LABELS


def test_seasonal_naive_repeats_last_year():
    y = pd.Series(
        np.arange(1, 25, dtype=float),
        index=pd.date_range("2012-01-01", periods=24, freq="MS"),
    )
    assert np.asarray(fc.seasonal_naive(y, 3)) == pytest.approx([13.0, 14.0, 15.0])
    assert np.asarray(fc.seasonal_naive(y, 14)[12:]) == pytest.approx([13.0, 14.0])


def test_seasonal_naive_growth():
    y = pd.Series(
        np.arange(1, 25, dtype=float),
        index=pd.date_range("2012-01-01", periods=24, freq="MS"),
    )
    growth = y.iloc[12:].sum() / y.iloc[:12].sum()
    expected = np.array([13.0, 14.0]) * growth
    assert np.asarray(fc.seasonal_naive_growth(y, 2)) == pytest.approx(expected)


def test_log_linear_recovers_exact_exponential_trend():
    t = np.arange(36, dtype=float)
    y = pd.Series(
        100.0 * np.exp(0.05 * t),
        index=pd.date_range("2012-01-01", periods=36, freq="MS"),
    )
    expected = 100.0 * np.exp(0.05 * np.array([36.0, 37.0, 38.0]))
    assert np.asarray(fc.log_linear(y, 3)) == pytest.approx(expected, rel=1e-6)


def test_wape_and_scores():
    bt = pd.DataFrame({
        "model": ["a", "a", "b", "b", "a"],
        "month": pd.to_datetime([
            "2014-01-01", "2014-02-01", "2014-01-01", "2014-02-01", "2015-01-01"
        ]),
        "actual": [100.0, 100.0, 100.0, 100.0, 100.0],
        "forecast": [90.0, 120.0, 100.0, 100.0, 0.0],
    })
    subset = bt[(bt["model"] == "a") & (bt["month"].dt.year == 2014)]
    assert fc.wape(subset) == pytest.approx(0.15)

    sc = fc.scores(bt, 2014)
    assert list(sc.index) == ["b", "a"]
    assert sc.loc["b"] == pytest.approx(0.0)
    assert sc.loc["a"] == pytest.approx(0.15)


def test_monthly_series_fills_missing_months_with_zero():
    df = pd.DataFrame({
        "Order Date": pd.to_datetime(["2014-01-15", "2014-01-20", "2014-03-02"]),
        "Sales": [10.0, 5.0, 7.0],
    })
    y = fc.monthly_series(df)
    assert list(y.index) == [
        pd.Timestamp("2014-01-01"),
        pd.Timestamp("2014-02-01"),
        pd.Timestamp("2014-03-01"),
    ]
    assert y.index.freqstr == "MS"
    assert np.asarray(y.values) == pytest.approx([15.0, 0.0, 7.0])


def test_safe_ratio_zero_denominator():
    out = safe_ratio(np.array([1.0, 2.0]), np.array([0.0, 4.0]))
    assert np.isnan(out[0])
    assert out[1] == pytest.approx(0.5)


def test_breakeven_discount_first_negative_band():
    bands = pd.Categorical(
        ["0%", "11-20%", "31-50%", ">50%", "0%", "1-10%", "21-30%"],
        categories=DISCOUNT_LABELS,
        ordered=True,
    )
    sensitivity = pd.DataFrame({
        "Sub-Category": ["Tables", "Tables", "Tables", "Tables", "Paper", "Paper", "Art"],
        "Discount Band": bands,
        "lines": [50, 50, 50, 50, 50, 50, 5],
        "sales": [100.0] * 7,
        "profit": [10.0, 2.0, -20.0, -40.0, 30.0, 25.0, -10.0],
        "margin": [0.10, 0.02, -0.20, -0.40, 0.30, 0.25, -0.10],
    })
    result = breakeven_discount(sensitivity, min_lines=30)
    assert list(result["Sub-Category"]) == ["Tables", "Paper"]
    assert result.iloc[0]["first_loss_band"] == "31-50%"
    assert result.iloc[0]["margin_no_discount"] == pytest.approx(0.10)
    assert result.iloc[1]["first_loss_band"] == "none observed"
    assert result.iloc[1]["margin_no_discount"] == pytest.approx(0.30)
    assert "Art" not in set(result["Sub-Category"])


def test_repeat_rate_within_only_counts_eligible_customers():
    df = pd.DataFrame({
        "Customer Key": ["C1", "C1", "C1", "C2", "C3", "C3", "C4"],
        "Order ID": ["O1", "O1", "O2", "O3", "O4", "O5", "O6"],
        "Order Date": pd.to_datetime([
            "2012-01-01",
            "2012-01-01",
            "2012-06-01",
            "2012-02-01",
            "2014-12-01",
            "2014-12-15",
            "2014-12-31",
        ]),
    })
    assert repeat_rate_within(df, 365) == pytest.approx(0.5)
