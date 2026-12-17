import json
from pathlib import Path

import pandas as pd
import pytest

from superstore import original_model as om

ROOT = Path(__file__).resolve().parents[1]


def test_brand_and_color_follow_original_m_rules():
    assert om.brand_from_name("Samsung Galaxy Mega 6.3") == "Samsung"
    assert om.brand_from_name("Hon Executive Chair, Black") == "Hon"
    assert om.brand_from_name("Xerox 194") is None
    assert om.color_from_name("Apple Smart Phone, Full Size") is None
    assert om.color_from_name("Hon Executive Chair, Black") == "Black"
    assert om.color_from_name("Sauder Bookcase, Metal, Space Gray") == "Space Gray"
    assert om.color_from_name("Xerox 194") is None


def test_brand_first_word_keeps_listed_brands():
    assert om.brand_first_word("Hon Executive Chair, Black") == "Hon"
    assert om.brand_first_word("Harbour Creations Table, Wood") == "Harbour Creations"
    assert om.brand_first_word("Xerox 194") == "Xerox"


def test_price_tier_thresholds():
    assert [om.price_tier(v) for v in (50, 50.01, 200, 200.01)] == ["Low", "Medium", "Medium", "High"]
    assert om.price_tier(float("nan")) == "Undefined"


def test_discount_columns():
    sales = pd.Series([100.0, 80.0, 50.0])
    disc = pd.Series([0.0, 0.2, 1.0])
    assert om.discount_amount_etl(sales, disc).tolist() == [0.0, 20.0, 50.0]
    assert om.original_sales(sales, disc).tolist() == [100.0, 100.0, 0.0]


def test_date_dimension_matches_original_calendar():
    d = om.dim_date_full()
    assert len(d) == 1493
    sunday = d[d["Date"] == "2012-01-01"].iloc[0]
    assert sunday["Day of Week"] == 0 and sunday["IsWeekend"] and sunday["DateKey"] == 20120101


def test_model_tables_and_late_flag(clean_small):
    model = om.build_original_model(clean_small)
    assert set(model) == {"FactSales", "DimOrderPriority", "DimShipMode", "DimProduct",
                          "DimGeography", "DimCustomer", "DimDateFull"}
    fact = model["FactSales"]
    assert len(fact) == len(clean_small)
    assert fact[["GeographyKey", "ShipModeKey", "OrderPriorityKey"]].notna().all().all()
    assert not fact["IsLateShipment"].any()
    kpi = om.original_kpis(fact)
    assert kpi["Revenue"] == pytest.approx(clean_small["Sales"].sum())


def test_customer_segment_branch_order():
    dates = pd.to_datetime(["2015-12-31", "2012-01-01", "2015-12-20"])
    fact = pd.DataFrame({"Customer ID": ["max", "lost", "lost2"], "Order ID": ["o1", "o2", "o3"],
                         "Sales": [10.0, 10.0, 10.0], "Order Date": dates})
    seg = om.customer_segment(fact)
    assert seg["max"] == "New Customers"
    assert seg["lost"] == "Lost Customers"


def test_notebook_constants_match_extracted_model():
    path = ROOT / "reports" / "metrics" / "original_vs_upgraded.json"
    original = json.loads(path.read_text())["original"]
    nb = json.loads((ROOT / "notebooks" / "00_complete_analysis.ipynb").read_text())
    src = "".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code")
    assert f'"Order lines": {original["rows"]}' in src
    assert f'"Revenue": {original["kpis"]["Revenue"]}' in src
    assert f'"Total Orders": {original["kpis"]["Total Orders"]}' in src
    assert f'"Late shipments (> 7 days)": {original["late_shipments"]}' in src


def test_extracted_original_code_is_in_repo():
    folder = ROOT / "powerbi" / "original_model"
    assert len(list((folder / "power_query").glob("*.pq"))) == 7
    assert "SAMEPERIODLASTYEAR" in (folder / "measures.dax").read_text()
    assert "CustomerSegment" in (folder / "calculated_columns.dax").read_text()


def test_retest_original_claims_shape(clean_small):
    from superstore.features import add_features
    from superstore.cleaning import add_customer_key
    claims = om.retest_original_claims(add_features(add_customer_key(clean_small)))
    assert len(claims) == 16
    assert set(claims["Holds"]) <= {"yes", "no"}
