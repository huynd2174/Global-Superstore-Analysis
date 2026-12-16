import pytest

from superstore import star_schema as ss


def test_star_schema_integrity(clean_small):
    tables = ss.build_star_schema(clean_small)
    assert ss.check_star_schema(tables) == []
    assert len(tables["FactSales"]) == len(clean_small)
    assert tables["FactSales"]["Sales"].sum() == pytest.approx(clean_small["Sales"].sum(), rel=1e-9)


def test_check_detects_orphan_keys(clean_small):
    tables = ss.build_star_schema(clean_small)
    tables["FactSales"].loc[0, "Product ID"] = "NOT-A-PRODUCT"
    assert any("Product ID" in p for p in ss.check_star_schema(tables))


def test_export_writes_csvs(clean_small, tmp_path):
    paths = ss.export_star_schema(ss.build_star_schema(clean_small), tmp_path)
    assert {p.name for p in paths} == {"FactSales.csv", "DimCustomer.csv", "DimProduct.csv",
                                       "DimGeography.csv", "DimShipMode.csv", "DimOrderPriority.csv",
                                       "DimDateFull.csv"}


def test_star_schema_keeps_original_tables_and_adds_customer_key(clean_small):
    tables = ss.build_star_schema(clean_small)
    assert "Customer Key" in tables["DimCustomer"] and "CustomerSegment" in tables["DimCustomer"]
    assert {"DiscountAmount_ETL", "OriginalSales", "ShippingDurationDays", "IsLateShipment"} <= set(tables["FactSales"])


def test_check_flags_negative_shipping_duration(clean_small):
    tables = ss.build_star_schema(clean_small)
    tables["FactSales"].loc[0, "ShippingDurationDays"] = -3
    assert any("negative" in p for p in ss.check_star_schema(tables))
