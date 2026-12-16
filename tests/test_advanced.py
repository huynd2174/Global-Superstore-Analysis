import pandas as pd
import pytest

from superstore import advanced as adv


def test_pareto_and_top_share():
    df = pd.DataFrame({"k": list("abcde"), "Sales": [50, 20, 15, 10, 5]})
    p = adv.pareto(df, "k")
    assert p["cum_value_share"].iloc[-1] == pytest.approx(1)
    assert adv.share_of_top(p, 0.2) == pytest.approx(0.5)


def test_abc_classes_cover_all_products(clean_small):
    abc = adv.abc_classes(clean_small)
    assert set(abc["abc_class"]) <= {"A", "B", "C"}
    summary = adv.abc_summary(abc)
    assert summary["revenue_share"].sum() == pytest.approx(1)
    assert abc.loc[abc["abc_class"] == "A", "Sales"].sum() / abc["Sales"].sum() >= 0.8


def test_basket_rules_detect_planted_pair():
    rows = []
    for i in range(100):
        items = ["Paper", "Art"] if i < 40 else (["Paper", "Tables"] if i < 70 else ["Art", "Phones"])
        rows += [{"Order ID": f"o{i}", "Sub-Category": s} for s in items]
    rules = adv.basket_rules(pd.DataFrame(rows), min_support=0.01)
    top = rules.iloc[0]
    assert {top["antecedent"], top["consequent"]} in ({"Paper", "Tables"}, {"Art", "Phones"})
    pa = rules[(rules["antecedent"] == "Paper") & (rules["consequent"] == "Art")].iloc[0]
    assert pa["support"] == pytest.approx(0.4)
    assert pa["confidence"] == pytest.approx(40 / 70)


def test_cohort_matrix_starts_at_one(clean_small):
    m = adv.cohort_matrix(clean_small, "Q")
    assert (m[0] == 1).all()
    assert (m.fillna(0) <= 1).all().all()


def test_loss_drivers_shares(clean_small):
    d = adv.loss_drivers(clean_small)
    assert 0 <= d["loss_share_from_high_discount"] <= 1
    assert d["total_loss"] >= 0


def test_discount_regression_recovers_negative_slope(clean_small):
    reg = adv.discount_regression(clean_small)
    assert reg["coef"] < 0                     # fixture margin = 0.25 - 1.2 * discount
    assert reg["coef"] == pytest.approx(-1.2 / 1, rel=0.1) or reg["ci_low"] < -1.2 < reg["ci_high"]
