import numpy as np
import pandas as pd
import pytest

from superstore import cleaning


@pytest.mark.parametrize("raw,expected", [("$31.10", 31.10), ("$-5.20", -5.20), ("20%", 0.20),
                                          ("3 value", 3.0), (7, 7.0), ("1,234.5", 1234.5)])
def test_parse_number(raw, expected):
    assert cleaning.parse_number(raw) == pytest.approx(expected)


def test_parse_number_bad_text_is_nan():
    assert np.isnan(cleaning.parse_number("n/a"))


def test_swap_day_month():
    swapped = cleaning.swap_day_month(pd.Series(pd.to_datetime(["2015-10-11"])))
    assert swapped.iloc[0] == pd.Timestamp("2015-11-10")


def test_canonical_label_prefers_mixed_case():
    s = pd.Series(["First Class", "First Class", "FIRST CLASS", "FIRST CLASS", "FIRST CLASS", "first ClasS"])
    assert cleaning.canonical_label(s).eq("First Class").all()


def test_canonical_label_title_cases_upper_lower_only_labels_and_keeps_single_spelling():
    s = pd.Series(["BAHRAIN", "BAHRAIN", "bahrain", "LATAM", "LATAM"])
    out = cleaning.canonical_label(s)
    assert out.tolist() == ["Bahrain", "Bahrain", "Bahrain", "LATAM", "LATAM"]


def _corrupt(raw):
    bad = raw.copy().astype({"Sales": object, "Quantity": object, "Discount": object})
    bad.loc[0, "Sales"] = f"${bad.loc[0, 'Sales']:.2f}"
    bad.loc[1, "Quantity"] = f"{bad.loc[1, 'Quantity']} value"
    bad.loc[2, "Ship Mode"] = "sTaNdArD cLaSs" if bad.loc[2, "Ship Mode"] == "Standard Class" else bad.loc[2, "Ship Mode"].upper()
    bad.loc[3, "Customer ID"] = bad.loc[3, "Customer ID"] + "   "
    # order date with day and month swapped (choose a row whose day <= 12 and day != month)
    swap_rows = bad.index[(bad["Order Date"].dt.day <= 12) & (bad["Order Date"].dt.day != bad["Order Date"].dt.month)]
    r = swap_rows[0]
    true_order_date = bad.loc[r, "Order Date"]
    bad.loc[r, "Order Date"] = cleaning.swap_day_month(pd.Series([true_order_date])).iloc[0]
    bad.loc[5, "Sales"] = 7.8e12                               # corrupted value
    dup = bad.iloc[[4]].copy()
    dup["Ship Mode"] = dup["Ship Mode"].str.lower()             # duplicate that differs only in case
    return pd.concat([bad, dup], ignore_index=True), r, true_order_date


def test_clean_repairs_every_injected_problem(raw_small):
    bad, r, true_date = _corrupt(raw_small)
    df, log = cleaning.clean(bad)
    assert cleaning.validate(df) == []
    assert len(df) == len(raw_small)
    assert log["duplicate_rows_removed"] == 1
    assert log["order_dates_explained_by_day_month_swap"] == log["order_dates_not_matching_order_id"] >= 1
    assert df.set_index("Row ID").loc[raw_small.loc[r, "Row ID"], "Order Date"] == true_date
    assert log["corrupted_sales_cells"] == 1
    assert df["Sales"].between(0.1, 25_000).all()
    assert df["Ship Mode"].nunique() == raw_small["Ship Mode"].nunique()
    assert not df["Customer ID"].str.endswith(" ").any()
    assert df["Quantity"].dtype.kind == "i"


def test_clean_keeps_clean_data_unchanged(raw_small):
    df, log = cleaning.clean(raw_small)
    assert log["numeric_cells_imputed"] == 0
    assert log["duplicate_rows_removed"] == 0
    assert df["Sales"].sum() == pytest.approx(raw_small["Sales"].sum())
    assert df["Profit"].sum() == pytest.approx(raw_small["Profit"].sum())


def test_ship_date_swap_is_repaired(raw_small):
    bad = raw_small.copy()
    i = bad.index[(bad["Ship Date"].dt.day <= 12) & (bad["Ship Date"].dt.day != bad["Ship Date"].dt.month)][0]
    true = bad.loc[i, "Ship Date"]
    bad.loc[i, "Ship Date"] = cleaning.swap_day_month(pd.Series([true])).iloc[0]
    df, log = cleaning.clean(bad)
    assert log["ship_dates_still_invalid"] == 0
    assert df.loc[df["Row ID"] == bad.loc[i, "Row ID"], "Ship Date"].iloc[0] == true


def test_customer_key_drops_us_region_digit():
    df = pd.DataFrame({"Order ID": ["CA-2014-AB10015140-41954", "CA-2013-AB10015140-41500"],
                       "Customer ID": ["AB-100151402", "AB-100151404"]})
    out = cleaning.add_customer_key(df)
    assert out["Customer Key"].tolist() == ["AB10015140", "AB10015140"]


def test_validate_flags_problems(clean_small):
    broken = clean_small.copy()
    broken.loc[0, "Discount"] = 1.5
    broken.loc[1, "Ship Date"] = broken.loc[1, "Order Date"] - pd.Timedelta(days=3)
    problems = cleaning.validate(broken)
    assert "discount outside 0..0.9" in problems
    assert "shipping lag outside 0..7 days" in problems
