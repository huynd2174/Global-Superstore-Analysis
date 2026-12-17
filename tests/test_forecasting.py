import numpy as np
import pandas as pd
import pytest

from superstore import forecasting as fc


def test_backtest_never_sees_the_future():
    """Changing the last months must not change forecasts made before them."""
    models = {k: fc.MODELS[k] for k in ("Seasonal naive + growth", "Log-linear trend + month", "Naive (last month)")}
    index = pd.date_range("2012-01-01", periods=36, freq="MS")
    y = pd.Series(100 + 10 * np.sin(np.arange(36)) + np.arange(36), index=index)
    changed = y.copy()
    changed.iloc[30:] *= 50
    a, b = fc.backtest(y, models), fc.backtest(changed, models)
    early = a["origin"] < index[30]
    np.testing.assert_allclose(a.loc[early, "forecast"], b.loc[early, "forecast"])
    assert not np.allclose(a.loc[~early, "forecast"], b.loc[~early, "forecast"])


def test_wape():
    assert fc.wape(pd.DataFrame({"actual": [100, 100], "forecast": [90, 120]})) == pytest.approx(0.15)


def test_seasonal_naive_growth():
    y = pd.Series([10.0] * 12 + [20.0] * 12, index=pd.date_range("2013-01-01", periods=24, freq="MS"))
    assert fc.seasonal_naive_growth(y, 2) == pytest.approx([40, 40])


def test_evaluate_selects_on_selection_year_only():
    index = pd.date_range("2012-01-01", periods=48, freq="MS")
    season = np.tile([1, 0.8, 1.1, 1, 1.2, 1.5, 1, 1.4, 1.6, 1.3, 1.8, 1.9], 4)
    y = pd.Series(100 * season * (1.2 ** (np.arange(48) / 12)), index=index)
    out = fc.evaluate(y)
    table = out["table"]
    assert out["summary"]["selected_model"] == table["wape_2014_selection"].idxmin()
    assert len(out["forecast"]) == 6
    assert (out["forecast"]["low_80"] <= out["forecast"]["forecast"]).all()
