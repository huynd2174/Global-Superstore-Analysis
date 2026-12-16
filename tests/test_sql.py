from pathlib import Path

import pandas as pd
import pytest

from superstore import sql_runner

SQL_DIR = Path(__file__).resolve().parents[1] / "sql"


@pytest.fixture
def results(clean_small):
    con = sql_runner.connect(clean_small)
    return sql_runner.run_all(con, sql_runner.load_queries(SQL_DIR))


def test_every_query_runs_and_returns_rows(results):
    assert len(results) == 11
    for name, frame in results.items():
        assert len(frame) > 0, name


def test_yearly_kpis_match_pandas(results, clean_small):
    sql = results["01_yearly_kpis"].set_index("order_year")["revenue"]
    pandas = clean_small.groupby("Order Year")["Sales"].sum().round(2)
    pd.testing.assert_series_equal(sql, pandas, check_names=False, check_index_type=False, atol=0.01)


def test_running_total_ends_at_yearly_total(results):
    monthly = results["03_monthly_trend"]
    monthly["year"] = pd.to_datetime(monthly["month"]).dt.year
    last = monthly.groupby("year")["ytd_revenue"].last()
    yearly = monthly.groupby("year")["revenue"].sum()
    pd.testing.assert_series_equal(last, yearly, check_names=False, atol=0.05)


def test_market_shares_sum_to_one(results):
    assert results["02_market_ranking"]["revenue_share"].sum() == pytest.approx(1, abs=1e-3)


def test_cohort_year_zero_is_full_retention(results):
    c = results["08_cohort_retention"]
    assert (c.loc[c["years_since_first"] == 0, "retention_rate"] == 1).all()
    assert (c["retention_rate"] <= 1).all()


def test_top_products_at_most_five_per_category(results):
    assert results["04_top_products_by_category"].groupby("category").size().max() <= 5


def test_queries_use_window_functions():
    queries = sql_runner.load_queries(SQL_DIR)
    assert sum(sql_runner.uses_window_function(q) for q in queries.values()) >= 6
    assert all(sql_runner.describe(q) for q in queries.values())


def test_original_customer_measures_match_pandas(clean_small):
    from superstore.cleaning import add_customer_key
    from superstore.features import add_features
    from superstore.sql_runner import connect, run_query
    df = add_features(add_customer_key(clean_small))
    query = (SQL_DIR / "11_original_customer_measures.sql").read_text()
    out = run_query(connect(df), query).set_index("order_year")
    first_year = df.groupby("Customer Key")["Order Date"].min().dt.year
    assert out["new_customers"].sum() == df["Customer Key"].nunique()
    total = df["Customer Key"].nunique()
    for year, row in out.iterrows():
        active = df.loc[df["Order Date"].dt.year == year, "Customer Key"]
        assert row["new_customers"] == (first_year == year).sum()
        assert row["returning_customers"] == active[active.map(first_year) < year].nunique()
        assert row["new_customers_original_dax"] == active.nunique()
        assert row["retained_customers_original_dax"] == total - active.nunique()
