"""Monthly revenue forecasting with a leakage-free rolling-origin backtest.

Design
  1. Every model is scored with a rolling origin: at each month it sees only the
     past and forecasts the next 1-3 months.
  2. The model is selected on 2014 forecasts and then scored once on 2015,
     which plays no part in the choice.
  3. The 2015 score is the reported accuracy. For the forward-looking 2016 H1
     forecast the selected model is refitted on all 48 months; its 80% range comes
     from the relative errors it made during the backtest.
"""

import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

HORIZON = 3
MIN_TRAIN = 24


def monthly_series(df: pd.DataFrame) -> pd.Series:
    y = df.set_index("Order Date")["Sales"].resample("MS").sum()
    y.index.freq = "MS"
    return y


def naive(y, h):
    return np.repeat(y.iloc[-1], h)


def seasonal_naive(y, h):
    return np.array([y.iloc[-12 + (i % 12)] for i in range(h)])


def seasonal_naive_growth(y, h):
    """Same month last year, scaled by the growth of the last 12 months over the 12 before."""
    growth = y.iloc[-12:].sum() / y.iloc[-24:-12].sum()
    return seasonal_naive(y, h) * growth


def log_linear(y, h):
    """log(revenue) ~ linear trend + month-of-year dummies."""
    def design(t, months):
        dummies = np.column_stack([(months == m).astype(float) for m in range(2, 13)])
        return np.column_stack([np.ones(len(t)), t, dummies])

    future = pd.date_range(y.index[-1], periods=h + 1, freq="MS")[1:]
    n = len(y)
    coef, *_ = np.linalg.lstsq(design(np.arange(n), y.index.month), np.log(y.values), rcond=None)
    return np.exp(design(np.arange(n, n + h), future.month) @ coef)


def holt_winters(y, h):
    fit = ExponentialSmoothing(y, trend="add", damped_trend=True, seasonal="mul", seasonal_periods=12).fit()
    return np.asarray(fit.forecast(h))


MODELS = {
    "Naive (last month)": naive,
    "Seasonal naive": seasonal_naive,
    "Seasonal naive + growth": seasonal_naive_growth,
    "Log-linear trend + month": log_linear,
    "Holt-Winters (damped, mult.)": holt_winters,
}


def backtest(y: pd.Series, models=None, horizon: int = HORIZON, min_train: int = MIN_TRAIN) -> pd.DataFrame:
    models = models or MODELS
    rows = []
    for origin in range(min_train, len(y)):
        train, steps = y.iloc[:origin], min(horizon, len(y) - origin)
        for name, model in models.items():
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                predicted = model(train, steps)
            for h in range(steps):
                rows.append((name, train.index[-1], y.index[origin + h], h + 1, y.iloc[origin + h], predicted[h]))
    return pd.DataFrame(rows, columns=["model", "origin", "month", "h", "actual", "forecast"])


def wape(d: pd.DataFrame) -> float:
    """Weighted absolute percentage error: total absolute error / total actual revenue."""
    return float((d["actual"] - d["forecast"]).abs().sum() / d["actual"].sum())


def scores(bt: pd.DataFrame, year: int) -> pd.Series:
    part = bt[bt["month"].dt.year == year]
    return part.groupby("model")[["actual", "forecast"]].apply(wape).sort_values()


def evaluate(y: pd.Series, selection_year: int = 2014, test_year: int = 2015, future: int = 6) -> dict:
    bt = backtest(y)
    selection, test = scores(bt, selection_year), scores(bt, test_year)
    best = selection.index[0]
    held_out = bt[(bt["model"] == best) & (bt["month"].dt.year == test_year)]
    bias = float((held_out["forecast"] - held_out["actual"]).sum() / held_out["actual"].sum())

    errors = bt[bt["model"] == best]
    ratio = errors["actual"] / errors["forecast"]
    low, high = ratio.quantile([0.1, 0.9])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        point = MODELS[best](y, future)
    months = pd.date_range(y.index[-1], periods=future + 1, freq="MS")[1:]
    forecast = pd.DataFrame({"month": months, "forecast": point, "low_80": point * low, "high_80": point * high})

    table = pd.DataFrame({f"wape_{selection_year}_selection": selection, f"wape_{test_year}_test": test})
    table = table.sort_values(f"wape_{selection_year}_selection")
    summary = {
        "selected_model": best,
        "wape_selection": round(float(selection[best]), 4),
        "wape_test": round(float(test[best]), 4),
        "wape_test_seasonal_naive": round(float(test["Seasonal naive"]), 4),
        "wape_test_by_horizon": {int(h): round(wape(g), 4) for h, g in held_out.groupby("h")},
        "bias_test": round(bias, 4),
    }
    return {"backtest": bt, "table": table, "summary": summary, "forecast": forecast}
