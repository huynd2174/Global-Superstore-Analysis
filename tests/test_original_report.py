import numpy as np
import pytest

from superstore import original_model as om
from superstore import original_report as orp


@pytest.fixture
def model(clean_small):
    return om.build_original_model(clean_small)


def test_measures_by_year_add_up(model, clean_small):
    m = orp.measures_by_year(model)
    years = [c for c in m.columns if c != "All years"]
    assert m.loc["Revenue", years].sum() == pytest.approx(clean_small["Sales"].sum())
    assert m.loc["Revenue", "All years"] == pytest.approx(clean_small["Sales"].sum())
    assert m.loc["Total Costs", "All years"] == pytest.approx(
        m.loc["Revenue", "All years"] - m.loc["Total Profit", "All years"])
    # original DAX: "new" = all active customers; fixed counts sum to all customers
    assert (m.loc["New Customers Count (original DAX)", years] == m.loc["Total Customers", years]).all()
    assert m.loc["New Customers Count (fixed)", years].sum() == clean_small["Customer ID"].nunique()
    first, second = years[0], years[1]
    growth = m.loc["Revenue", second] / m.loc["Revenue", first] - 1
    assert m.loc["Sales YoY Growth %", second] == pytest.approx(growth)


def test_asptd_is_mean_over_days_with_sales(model):
    lines = orp.sales_lines(model)
    m = orp.measures_by_year(model)
    daily = lines.groupby("OrderDate")["Sales"].sum()
    assert m.loc["Average Sales per Transaction Day", "All years"] == pytest.approx(daily.mean())


def test_report_pages_cover_all_original_pages(model):
    pages = orp.report_pages(model)
    assert list(pages) == ["Overview", "Product", "Customer", "Geographic", "Discount", "Operations"]
    assert pages["Overview"]["Revenue by segment"]["share"].sum() == pytest.approx(1)
    top10 = pages["Customer"]["Top 10 customers by profit"]
    assert top10["Total Profit"].is_monotonic_decreasing


def test_margin_drivers_split_exactly(model):
    d = orp.margin_drivers(orp.sales_lines(model))
    lines = orp.sales_lines(model)
    overall = lines["Profit"].sum() / lines["Sales"].sum()
    np.testing.assert_allclose(d["margin"] - overall, d["gap_to_overall"], atol=1e-9)
