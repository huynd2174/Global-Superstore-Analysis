"""Integration test on the real workbook (skipped when it is not available)."""

from pathlib import Path

import pytest

from superstore import cleaning

RAW = Path(__file__).resolve().parents[1] / "data" / "raw" / "global_superstore_2016_with_errors.xlsx"


@pytest.mark.skipif(not RAW.exists(), reason="raw workbook not present")
def test_full_dataset_cleaning_log():
    df, log = cleaning.clean(cleaning.load_raw(RAW))
    assert cleaning.validate(df) == []
    assert log["raw_rows"] == 51802
    assert log["clean_rows"] == 51290
    assert log["orders"] == 25728
    assert log["order_dates_not_matching_order_id"] == log["order_dates_explained_by_day_month_swap"] == 115
    assert log["ship_dates_still_invalid"] == 0
    assert round(log["total_sales"]) == 12642502
    assert round(log["total_profit"]) == 1467529
    keyed = cleaning.add_customer_key(df)
    assert keyed["Customer Key"].nunique() == 15707
    assert keyed.loc[keyed["Country"] == "United States", "Customer Key"].nunique() == 793
