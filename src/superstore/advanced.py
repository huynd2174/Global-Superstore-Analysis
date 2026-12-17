"""Pareto/ABC, cohorts, discount sensitivity, loss drivers and market basket analysis."""

from itertools import combinations

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf


# ------------------------------------------------------------------ Pareto / ABC
def pareto(df: pd.DataFrame, key: str, value: str = "Sales") -> pd.DataFrame:
    """Entities sorted by value with cumulative share of entities and of value."""
    totals = df.groupby(key)[value].sum().sort_values(ascending=False)
    out = totals.to_frame(value)
    out["cum_value_share"] = totals.cumsum() / totals.sum()
    out["cum_entity_share"] = np.arange(1, len(totals) + 1) / len(totals)
    return out


def share_of_top(pareto_frame: pd.DataFrame, top_share: float = 0.2) -> float:
    """Share of total value produced by the top `top_share` of entities."""
    n = max(1, int(round(len(pareto_frame) * top_share)))
    return float(pareto_frame["cum_value_share"].iloc[n - 1])


def abc_classes(df: pd.DataFrame, key: str = "Product ID", a: float = 0.8, b: float = 0.95) -> pd.DataFrame:
    """A = products making the first 80% of revenue, B = next 15%, C = last 5%."""
    p = pareto(df, key)
    previous = p["cum_value_share"].shift(fill_value=0)
    p["abc_class"] = np.select([previous < a, previous < b], ["A", "B"], default="C")
    profit = df.groupby(key)["Profit"].sum()
    p["Profit"] = profit.reindex(p.index)
    return p


def abc_summary(abc: pd.DataFrame) -> pd.DataFrame:
    s = abc.groupby("abc_class").agg(products=("Sales", "size"), revenue=("Sales", "sum"), profit=("Profit", "sum"),
                                     loss_making_products=("Profit", lambda x: int((x < 0).sum())))
    s["product_share"] = s["products"] / s["products"].sum()
    s["revenue_share"] = s["revenue"] / s["revenue"].sum()
    s["profit_share"] = s["profit"] / s["profit"].sum()
    s["margin"] = s["profit"] / s["revenue"]
    return s


# ------------------------------------------------------------------ cohorts
def cohort_matrix(df: pd.DataFrame, freq: str = "Q") -> pd.DataFrame:
    """Share of each acquisition cohort that ordered in each later period."""
    period = df["Order Date"].dt.to_period(freq)
    d = pd.DataFrame({"customer": df["Customer Key"], "period": period}).drop_duplicates()
    d["cohort"] = d.groupby("customer")["period"].transform("min")
    d["age"] = (d["period"] - d["cohort"]).apply(lambda x: x.n)
    counts = d.pivot_table(index="cohort", columns="age", values="customer", aggfunc="nunique")
    return counts.div(counts[0], axis=0)


def repeat_rate_within(df: pd.DataFrame, days: int = 365) -> float:
    """Share of customers whose second order came within `days` of the first,
    among customers acquired early enough to be observed for `days`."""
    orders = df.groupby(["Customer Key", "Order ID"])["Order Date"].first().reset_index()
    orders = orders.sort_values(["Customer Key", "Order Date"])
    first = orders.groupby("Customer Key")["Order Date"].min()
    second = orders.groupby("Customer Key")["Order Date"].apply(lambda s: s.iloc[1] if len(s) > 1 else pd.NaT)
    eligible = first <= df["Order Date"].max() - pd.Timedelta(days=days)
    within = (second - first).dt.days <= days
    return float(within[eligible].mean())


# ------------------------------------------------------------------ discounts
def discount_sensitivity(df: pd.DataFrame) -> pd.DataFrame:
    """Profit margin by sub-category and discount band (line-item weighted by sales)."""
    g = df.groupby(["Sub-Category", "Discount Band"], observed=True).agg(
        lines=("Sales", "size"), sales=("Sales", "sum"), profit=("Profit", "sum"))
    g["margin"] = g["profit"] / g["sales"]
    return g.reset_index()


def breakeven_discount(sensitivity: pd.DataFrame, min_lines: int = 30) -> pd.DataFrame:
    """Lowest discount band at which a sub-category's aggregate margin turns negative."""
    order = list(pd.Categorical(sensitivity["Discount Band"]).categories)
    rows = []
    for sub, g in sensitivity[sensitivity["lines"] >= min_lines].groupby("Sub-Category"):
        g = g.set_index("Discount Band").reindex([b for b in order if b in set(g["Discount Band"])])
        negative = g[g["margin"] < 0]
        rows.append({
            "Sub-Category": sub,
            "margin_no_discount": g["margin"].get("0%", np.nan),
            "first_loss_band": negative.index[0] if len(negative) else "none observed",
        })
    return pd.DataFrame(rows).sort_values("margin_no_discount")


def discount_regression(df: pd.DataFrame):
    """OLS of line-level profit margin on discount with sub-category and market fixed effects.

    Controls for product mix and market, but discounts are still not randomly
    assigned, so the coefficient is an association, not a causal effect.
    """
    d = df[["Profit Margin", "Discount", "Sub-Category", "Market"]].rename(
        columns={"Profit Margin": "margin", "Sub-Category": "sub", "Market": "market"})
    model = smf.ols("margin ~ Discount + C(sub) + C(market)", data=d).fit(cov_type="HC1")
    ci = model.conf_int().loc["Discount"]
    return {"coef": float(model.params["Discount"]), "ci_low": float(ci[0]), "ci_high": float(ci[1]),
            "r2": float(model.rsquared), "n": int(model.nobs)}


def loss_drivers(df: pd.DataFrame, high_discount: float = 0.3) -> dict:
    losses = df.loc[df["Profit"] < 0]
    total_loss = -losses["Profit"].sum()
    by_sub = (-losses.groupby("Sub-Category")["Profit"].sum()).sort_values(ascending=False) / total_loss
    return {
        "loss_lines": int(len(losses)),
        "loss_line_share": float(len(losses) / len(df)),
        "total_loss": float(total_loss),
        "loss_share_from_high_discount": float(-losses.loc[losses["Discount"] > high_discount, "Profit"].sum() / total_loss),
        "line_share_with_high_discount": float((df["Discount"] > high_discount).mean()),
        "top_loss_subcategories": by_sub.head(5).round(4).to_dict(),
    }


# ------------------------------------------------------------------ market basket
def basket_rules(df: pd.DataFrame, item: str = "Sub-Category", min_support: float = 0.005) -> pd.DataFrame:
    """Pairwise association rules between items bought in the same order.

    Support, confidence and lift are computed over multi-item orders only.
    """
    baskets = df.groupby("Order ID")[item].apply(lambda s: sorted(set(s)))
    baskets = baskets[baskets.map(len) >= 2]
    n = len(baskets)
    item_count = pd.Series([i for b in baskets for i in b]).value_counts()
    pair_count = pd.Series([p for b in baskets for p in combinations(b, 2)]).value_counts()
    rows = []
    for (a, b), c in pair_count.items():
        support = c / n
        if support < min_support:
            continue
        for lhs, rhs in ((a, b), (b, a)):
            confidence = c / item_count[lhs]
            rows.append({"antecedent": lhs, "consequent": rhs, "support": support,
                         "confidence": confidence, "lift": confidence / (item_count[rhs] / n), "orders": int(c)})
    rules = pd.DataFrame(rows)
    if rules.empty:
        return rules
    return rules.sort_values(["lift", "support"], ascending=False).reset_index(drop=True).assign(baskets=n)
