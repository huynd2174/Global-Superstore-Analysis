"""Cell content of notebooks/00_complete_analysis.ipynb (see build_notebook.py).

Numbers quoted in Markdown cells refer to the full dataset (QUICK_RUN = False).
They are checked against reports/metrics/key_metrics.json by tests/test_notebook.py.
"""

CELLS = [
# =============================================================== 1-4 overview
("md", r"""
# Global Retail Analytics: Customer Segmentation, Profitability and Business Intelligence

**Author:** Duc Huy Nguyen · **Data:** Global Superstore 2016 ("with errors" edition), 2012-2015 · **Runs on:** Kaggle or local Python, CPU only, no API keys

## 1. Project Overview

This notebook upgrades an earlier **Power BI course project** on the same data (`powerbi/22024528_NguyenDucHuy_GK.pbix`). The original report's Power Query ETL, DAX measures and customer-segment rule were extracted from the `.pbix` and ported to Python (`original_model.py`, 100% parity with the values stored in the report); everything below starts from that model and extends it. In one Run All it:

1. repairs a deliberately corrupted sales extract, documents every fix and reconciles the result with the original Power BI model (8.1),
2. explores revenue, profit, discounts, customers, products and shipping, and re-tests the original report's insights (10.11),
3. answers the business questions in **SQL (DuckDB)** with CTEs and window functions, including the original customer DAX measures (11),
4. segments customers with **RFM** rules and **K-Means**, and compares both with the original DAX segments (12.2),
5. runs cohort retention, Pareto/ABC, discount sensitivity and market basket analysis,
6. forecasts monthly revenue with a leakage-free rolling-origin backtest,
7. rebuilds the original report's **star schema** from the cleaned data and exports it with figures and metric tables to `outputs/`.

Every number in the findings is computed below. Correlation is never presented as causation.
"""),
("md", r"""
## 2. Business Context

The retailer sells Furniture, Office Supplies and Technology to consumers, corporate buyers and home offices in 165 countries grouped into five markets. Revenue grew every year, but leadership wants to know whether growth is **profitable** and **repeatable**:

* Where is money made and where is it lost?
* Are discounts buying growth or destroying margin?
* Which customers are worth retaining, and how many come back?
* What revenue should be planned for next season?

The original version of this project answered part of these questions in a Power BI report (kept in `powerbi/`). This notebook adds a reproducible Python/SQL pipeline behind it.
"""),
("md", r"""
## 3. Research Questions

| # | Business question | Where it is answered |
|---|---|---|
| Q1 | Which markets generate the highest revenue, and at what margin? | 10.3, SQL 02 |
| Q2 | Which products and sub-categories have high sales but low profit? | 10.4, 10.9, SQL 04-05 |
| Q3 | How are discounts associated with profitability? | 10.5, 12.5, SQL 06 |
| Q4 | Which customer segments are most valuable? | 12.1-12.2, SQL 07, SQL 10 |
| Q5 | Which regions deserve more investment? | 10.3, 10.10 |
| Q6 | What are the major sources of financial loss? | 10.9, 12.5 |
| Q7 | How well are customers retained, and how can retention improve? | 12.3, SQL 08 |
| Q8 | How does shipping performance vary across markets? | 10.7, SQL 09 |
| Q9 | How much revenue should be expected in the next months? | 13-14 |
"""),
("md", r"""
## 4. Dataset Description

| Item | Value |
|---|---|
| Source | Global Superstore 2016 sample data (Tableau), "with errors" teaching edition included in this repository at `data/raw/global_superstore_2016_with_errors.xlsx` |
| Grain | one row per order line (product within an order) |
| Raw size | 51,802 rows × 24 columns |
| Period | 2012-01-01 to 2015-12-31 |
| Key fields | Order ID/Date, Ship Date/Mode, Customer, Segment, Market/Region/Country, Product, Category, Sales, Quantity, Discount, Profit, Shipping Cost, Order Priority |

**Important caveat.** Global Superstore is a synthetic teaching dataset: the same ~800 customer names reappear in every country, and shipping time is a fixed function of ship mode. It is ideal for demonstrating methods, but conclusions describe this dataset, not a real company. A full data dictionary is in `docs/data_dictionary.md`.
"""),
# =============================================================== 5 setup
("md", r"""
## 5. Environment Setup

**What:** import libraries that are pre-installed on Kaggle (pandas, numpy, scikit-learn, statsmodels, duckdb, matplotlib, seaborn, plotly), fix the random seed, and choose the run mode.

* `QUICK_RUN = True` uses the bundled 5,000-row sample (`data/sample/superstore_sample.csv`) to test the pipeline in under a minute. Results from the sample are **not** business results.
* Set the environment variable `SUPERSTORE_DATA` to point to a specific file if auto-detection does not find it.
"""),
("code", r"""
import json
import os
import random
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from IPython.display import display, Markdown

QUICK_RUN = os.environ.get("SUPERSTORE_QUICK_RUN", "0") == "1"   # set True to test on the sample
SEED = 42
random.seed(SEED)
np.random.seed(SEED)
warnings.filterwarnings("ignore", category=FutureWarning)
pd.set_option("display.max_columns", 30)
pd.set_option("display.width", 160)
pd.set_option("display.float_format", lambda v: f"{v:,.4f}")
NOTEBOOK_START = time.time()
print("QUICK_RUN =", QUICK_RUN)
"""),
("md", r"""
### 5.1 Helper functions

The next cells contain the project's helper modules. In the GitHub repository they live in `src/superstore/` and `sql/` and are unit-tested; they are copied here so the notebook runs on Kaggle without cloning the repository. Collapse these cells on a first read: each function is used and explained in the sections below.
"""),
("modules", None),
("code", r"""
set_style()
OUT = output_dir()
REPO = find_repo_root()
# Figures and metric tables for the README are also written to reports/ when the
# notebook runs inside the repository on the full dataset.
REPORTS = REPO / "reports" if (REPO is not None and not QUICK_RUN and not is_kaggle()) else None
FIG_DIRS = [OUT / "figures"] + ([REPORTS / "figures"] if REPORTS else [])
METRICS = {}


def savefig(fig, name):
    for folder in FIG_DIRS:
        folder.mkdir(parents=True, exist_ok=True)
        save(fig, folder, name)
    plt.show()


def save_table(df, name, index=False):
    df.to_csv(OUT / "tables" / f"{name}.csv", index=index)
    if REPORTS:
        (REPORTS / "metrics").mkdir(parents=True, exist_ok=True)
        df.to_csv(REPORTS / "metrics" / f"{name}.csv", index=index)


print("Outputs folder:", OUT)
print("Reports folder:", REPORTS)
"""),
# =============================================================== 6 loading
("md", r"""
## 6. Data Loading

**What:** locate the data file (Kaggle input folder, repository `data/raw/`, or `SUPERSTORE_DATA`) and read it without any cleaning, so the quality problems can be measured first.
"""),
("code", r"""
DATA_PATH = find_raw_data(quick_run=QUICK_RUN)
raw = load_raw(DATA_PATH)
print(f"Loaded {DATA_PATH.name}: {raw.shape[0]:,} rows x {raw.shape[1]} columns")
display(raw.head(3).T)
"""),
# =============================================================== 7 quality
("md", r"""
## 7. Data Quality Assessment

**What:** profile the raw table before touching it. **Why:** silent quality problems (a label written five ways, numbers stored as text, duplicated rows) bias every downstream aggregate, so each problem is measured and then fixed explicitly.
"""),
("code", r"""
text_cols = ["Ship Mode", "Segment", "Region", "Category", "Sub-Category", "Country", "State", "City"]
profile = pd.DataFrame({
    "distinct_raw": [raw[c].nunique() for c in text_cols],
    "distinct_ignoring_case_and_spaces": [raw[c].str.strip().str.lower().nunique() for c in text_cols],
}, index=text_cols)
display(profile)

numeric_as_text = {c: int(raw[c].map(lambda v: isinstance(v, str)).sum()) for c in NUMERIC_COLS}
print("Numeric cells stored as text:", numeric_as_text)
print("Examples:", raw.loc[raw["Sales"].map(lambda v: isinstance(v, str)), "Sales"].head(3).tolist(),
      raw.loc[raw["Quantity"].map(lambda v: isinstance(v, str)), "Quantity"].head(3).tolist())
print("Rows sharing a Row ID:", int(raw["Row ID"].duplicated().sum()))
print("Missing values per column:", raw.isna().sum()[lambda s: s > 0].to_dict())
numeric = raw[["Sales", "Quantity", "Profit"]].apply(lambda s: s.map(parse_number))
print("Max Sales / Quantity / Profit before cleaning:", numeric.max().round(0).to_dict())
"""),
("md", r"""
**What we found.** On the full file: Ship Mode is written in 845 different ways for 4 real values, 5,187 numeric cells are text (`"$31.10"`, `"20%"`, `"3 value"`), 512 rows repeat an existing Row ID, and a few cells hold impossible values (Sales of $7.8 trillion). Postal Code is missing for ~80% of rows because it only exists for US addresses, so it is kept as-is and never used.

A less obvious check: the last five digits of every Order ID (`CA-2014-AB10015140-41954`) are the order date as an Excel serial number. That gives an independent source of truth for Order Date, which exposes dates whose day and month were swapped.
"""),
# =============================================================== 8 cleaning
("md", r"""
## 8. Data Cleaning

**What:** apply `clean()` and print its log. Each rule is deliberately conservative:

| Problem | Rule |
|---|---|
| Extra spaces | collapse and strip in every text column |
| Inconsistent case | map variants to the most common mixed-case spelling |
| Numbers as text | parse `$`, `%`, `value` suffixes |
| Duplicates | drop repeated Row IDs (verified identical after normalisation) |
| Order Date | replace by the date encoded in the Order ID |
| Ship Date | swap day/month when the shipping lag falls outside 0-7 days |
| Corrupted numbers | out-of-range cells set to missing and rebuilt from the same product's median unit price and the sub-category's median margin at that discount |
"""),
("code", r"""
clean_df, quality_log = clean(raw)
problems = validate(clean_df)
assert not problems, problems
display(pd.Series(quality_log, name="value").to_frame())
METRICS["data_quality"] = quality_log
with open(OUT / "tables" / "data_quality.json", "w") as f:
    json.dump(quality_log, f, indent=2)
if REPORTS:
    (REPORTS / "metrics").mkdir(parents=True, exist_ok=True)
    (REPORTS / "metrics" / "data_quality.json").write_text(json.dumps(quality_log, indent=2))
print("All validation checks passed.")
"""),
("md", r"""
**What we found.** 51,802 raw rows become 51,290 clean order lines in 25,728 orders. All 115 Order Dates that disagreed with the Order ID are explained by a day/month swap, which confirms the rule rather than assuming it. 122 Ship Dates were repaired the same way, after which every shipping lag is between 0 and 7 days. Only 10 numeric cells had to be imputed, so imputation cannot move any headline figure. The cleaned totals ($12.64M revenue, $1.47M profit) match the KPI cards of the original Power BI report; 8.1 reconciles the two line by line.
"""),
("md", r"""
### 8.1 Reconciliation with the original Power BI ETL

**What:** the original project did its ETL in Power Query and its logic in DAX inside `powerbi/22024528_NguyenDucHuy_GK.pbix`. That code is extracted verbatim to `powerbi/original_model/` and ported to Python in `original_model.py` (same tables, keys, columns and thresholds). Checked against the data stored in the `.pbix`, the port reproduces 100% of the derived values (Brand, Color, Product Price Tier, DiscountAmount_ETL, OriginalSales, CustomerSegment, calendar). Here the original ETL is run on the cleaned data and compared with what the original model loaded.
"""),
("code", r"""
# Values loaded in the original .pbix, read with scripts/extract_pbix_model.py
# (full output: reports/metrics/original_vs_upgraded.json; a test keeps these in sync).
ORIGINAL_MODEL = {"Order lines": 51281, "Revenue": 12640483.77, "Total Profit": 1467177.68,
                  "Total Orders": 25723, "Total Customers": 17414,
                  "Average Shipping Duration Days": 3.9451, "Negative shipping durations": 128,
                  "Late shipments (> 7 days)": 109}
orig_model = build_original_model(clean_df)
orig_kpi = original_kpis(orig_model["FactSales"])
fact0 = orig_model["FactSales"]
recon = pd.DataFrame({
    "Original Power BI model": ORIGINAL_MODEL,
    "Original ETL on cleaned data": {
        "Order lines": len(fact0), "Revenue": orig_kpi["Revenue"], "Total Profit": orig_kpi["Total Profit"],
        "Total Orders": orig_kpi["Total Orders"], "Total Customers": orig_kpi["Total Customers"],
        "Average Shipping Duration Days": orig_kpi["Average Shipping Duration Days"],
        "Negative shipping durations": int((fact0["ShippingDurationDays"] < 0).sum()),
        "Late shipments (> 7 days)": int(fact0["IsLateShipment"].sum())},
})
display(recon.round(2))
METRICS["original_model_reconciliation"] = {k: {i: float(v) for i, v in col.items()} for k, col in recon.items()}
"""),
("md", r"""
**What we found.** Totals move by less than 0.03%: the cleaned data restores 9 order lines that the original load dropped. The real difference is in the dates. The original model loaded the day/month-swapped dates as they were, so 128 lines had negative shipping durations (down to -320 days) and all 109 "late shipments" (> 7 days) were date errors. After cleaning, every shipment takes 0-7 days, so the original `Late Shipment Rate %` measure (0.21%) was measuring data-entry errors, not late deliveries, and has no signal on this dataset. The original `Total Customers` (17,414 Customer IDs) also over-counts people, because US Customer IDs carry a regional digit (section 9).
"""),
# =============================================================== 9 features
("md", r"""
## 9. Feature Engineering

**What:** add analysis columns: order year/month/quarter, shipping days, gross (pre-discount) sales, discount amount, profit margin, a loss flag and discount bands.

**Customer identity.** The source `Customer ID` adds a regional digit for US customers, so one US customer can carry up to four IDs, and 11 orders even mix two of them. The middle segment of the Order ID (`AB10015140`) encodes *customer + country* without that digit. Using it as `Customer Key` gives exactly 793 US customers, the known customer count of the US Superstore dataset, and each key maps to one country and one name. All customer analytics below use this key; a customer therefore means *a customer account in one country*.
"""),
("code", r"""
df = add_features(add_customer_key(clean_df))
orders = order_table(df)
print(f"Customer IDs in source: {df['Customer ID'].nunique():,} -> Customer Keys: {df['Customer Key'].nunique():,}")
print("US customers:", df.loc[df["Country"] == "United States", "Customer Key"].nunique())
print(f"Lines per order: {orders['lines'].mean():.2f}")
display(df[["Order ID", "Customer Key", "Order Date", "Shipping Days", "Sales", "Gross Sales",
            "Discount", "Discount Band", "Profit", "Profit Margin"]].head())
"""),
# =============================================================== 10 EDA
("md", r"""
## 10. Exploratory Data Analysis

### 10.1 Headline KPIs and growth
"""),
("code", r"""
yearly = df.groupby("Order Year").agg(revenue=("Sales", "sum"), profit=("Profit", "sum"),
                                      orders=("Order ID", "nunique"), customers=("Customer Key", "nunique"))
yearly["margin"] = yearly["profit"] / yearly["revenue"]
yearly["revenue_growth"] = yearly["revenue"].pct_change()
display(yearly)

kpi = {
    "revenue": float(df["Sales"].sum()), "profit": float(df["Profit"].sum()),
    "profit_margin": float(df["Profit"].sum() / df["Sales"].sum()),
    "orders": int(df["Order ID"].nunique()), "customers": int(df["Customer Key"].nunique()),
    "order_lines": int(len(df)), "products": int(df["Product ID"].nunique()), "countries": int(df["Country"].nunique()),
    "revenue_cagr_2012_2015": float((yearly["revenue"].iloc[-1] / yearly["revenue"].iloc[0]) ** (1 / (len(yearly) - 1)) - 1),
}
METRICS["kpi"] = kpi

fig, axes = plt.subplots(1, 2, figsize=(12, 4))
years = yearly.index.astype(str)
axes[0].bar(years, yearly["revenue"], color=PALETTE[0], width=0.6)
axes[1].bar(years, yearly["profit"], color=PALETTE[0], width=0.6)
for ax, col, title in [(axes[0], "revenue", "Revenue by year"), (axes[1], "profit", "Profit by year")]:
    money_axis(ax)
    ax.set_title(title)
    ax.grid(axis="x", visible=False)
    for x, v in zip(years, yearly[col]):
        ax.text(x, v, money(v), ha="center", va="bottom", fontsize=9, color=TEXT)
subtitle(axes[0], f"Compound annual growth {kpi['revenue_cagr_2012_2015']:.1%}")
subtitle(axes[1], "Margin stayed between 11.0% and 12.0% every year")
savefig(fig, "01_yearly_revenue_profit")
"""),
("md", r"""
**What we found.** Revenue grew from $2.26M (2012) to $4.30M (2015), a compound annual growth rate of 23.9%, and profit grew at a similar pace. Margin stayed in a narrow 11.0-12.0% band, so growth came from volume (orders up from 4,515 to 8,857) rather than from better pricing. **Why it matters:** the business scales, but it is not becoming more profitable per dollar sold, which points at the discount and product-mix questions below.
"""),
("md", "### 10.2 Monthly trend and seasonality"),
("code", r"""
monthly = df.groupby("Order Month").agg(revenue=("Sales", "sum"), profit=("Profit", "sum"))
monthly["ma3"] = monthly["revenue"].rolling(3).mean()
season = df.groupby(df["Order Date"].dt.month)["Sales"].sum()
season_share = season / season.sum()

fig, axes = plt.subplots(1, 2, figsize=(13, 4), gridspec_kw={"width_ratios": [2.2, 1]})
ax = axes[0]
ax.plot(monthly.index, monthly["revenue"], color=PALETTE[0], lw=1.2, alpha=0.45, label="Monthly revenue")
ax.plot(monthly.index, monthly["ma3"], color=PALETTE[0], lw=2.2, label="3-month moving average")
money_axis(ax)
ax.set_title("Monthly revenue, 2012-2015")
subtitle(ax, "Revenue rises through the year and peaks in Q4; June, August-September and November-December are strongest")
ax.legend(loc="upper left")
ax = axes[1]
ax.bar(season_share.index, season_share.values, color=[PALETTE[0] if m in (11, 12) else NEUTRAL for m in season_share.index])
percent_axis(ax)
ax.set_xticks(range(1, 13))
ax.set_title("Share of 4-year revenue by month")
ax.grid(axis="x", visible=False)
savefig(fig, "02_monthly_trend")
METRICS["seasonality"] = {"q4_revenue_share": float(season_share.loc[[10, 11, 12]].sum()),
                          "best_month": int(season_share.idxmax()), "worst_month": int(season_share.idxmin())}
print(METRICS["seasonality"])
"""),
("md", r"""
**What we found.** There is a strong, repeating seasonal pattern: Q4 (October-December) carries 34% of revenue, while January-February are the weakest months. **What next:** inventory and staffing plans should follow this curve, and the forecast in Section 13 uses month-of-year seasonality explicitly.
"""),
("md", "### 10.3 Market performance (Q1, Q5)"),
("code", r"""
market = df.groupby("Market").agg(revenue=("Sales", "sum"), profit=("Profit", "sum"), avg_discount=("Discount", "mean"))
market["margin"] = market["profit"] / market["revenue"]
market["revenue_share"] = market["revenue"] / market["revenue"].sum()
market = market.sort_values("revenue")
display(market.sort_values("revenue", ascending=False))

fig, axes = plt.subplots(1, 3, figsize=(15, 3.8), sharey=True)
colors = [MARKET_COLORS[m] for m in market.index]
axes[0].barh(market.index, market["revenue"], color=colors)
money_axis(axes[0], "x"); axes[0].set_title("Revenue")
axes[1].barh(market.index, market["margin"], color=colors)
percent_axis(axes[1], "x", 1); axes[1].set_title("Profit margin")
axes[2].barh(market.index, market["avg_discount"], color=colors)
percent_axis(axes[2], "x"); axes[2].set_title("Average discount")
for ax, col, fmt in [(axes[0], "revenue", money), (axes[1], "margin", lambda v: f"{v:.1%}"), (axes[2], "avg_discount", lambda v: f"{v:.1%}")]:
    ax.grid(axis="y", visible=False)
    for y, v in zip(market.index, market[col]):
        ax.text(v, y, " " + fmt(v), va="center", fontsize=9, color=TEXT)
subtitle(axes[0], "Asia Pacific sells most; Europe earns the best margin with the lowest discounts")
savefig(fig, "03_market_performance")
METRICS["markets"] = market[["revenue", "profit", "margin", "avg_discount", "revenue_share"]].round(4).to_dict(orient="index")
"""),
("md", r"""
**What we found.** Asia Pacific is the largest market (32% of revenue) but has the lowest margin (10.0%) and the highest average discount (18%). Europe is second in revenue but first in margin (13.7%) and gives roughly half the average discount (9%). Across markets, higher average discount goes together with lower margin. **Why it matters:** "invest where revenue is highest" would point to Asia Pacific, but the margin evidence says Europe and USCA convert sales into profit more efficiently. Asia Pacific's discount policy is the first lever to review.
"""),
("md", "### 10.4 Category and sub-category profitability (Q2)"),
("code", r"""
sub = df.groupby(["Category", "Sub-Category"]).agg(revenue=("Sales", "sum"), profit=("Profit", "sum"),
                                                   avg_discount=("Discount", "mean")).reset_index()
sub["margin"] = sub["profit"] / sub["revenue"]
sub = sub.sort_values("profit")

fig, axes = plt.subplots(1, 2, figsize=(14, 5.5), sharey=True)
axes[0].barh(sub["Sub-Category"], sub["revenue"], color=[CATEGORY_COLORS[c] for c in sub["Category"]])
money_axis(axes[0], "x"); axes[0].set_title("Revenue by sub-category")
axes[1].barh(sub["Sub-Category"], sub["profit"], color=[RED if p < 0 else BLUE for p in sub["profit"]])
money_axis(axes[1], "x"); axes[1].set_title("Profit by sub-category")
axes[1].axvline(0, color=TEXT_2, lw=0.8)
for y, p, m in zip(sub["Sub-Category"], sub["profit"], sub["margin"]):
    axes[1].text(p, y, f" {m:.1%}" if p >= 0 else f"{m:.1%} ", va="center", ha="left" if p >= 0 else "right", fontsize=8.5, color=TEXT)
from matplotlib.patches import Patch
axes[0].legend(handles=[Patch(color=v, label=k) for k, v in CATEGORY_COLORS.items()], loc="lower right")
subtitle(axes[1], "Labels show profit margin. Tables lose money despite $0.76M in sales")
for ax in axes:
    ax.grid(axis="y", visible=False)
savefig(fig, "04_subcategory_profit")
display(sub.sort_values("revenue", ascending=False).reset_index(drop=True))
METRICS["tables_subcategory"] = sub.set_index("Sub-Category").loc["Tables", ["revenue", "profit", "margin", "avg_discount"]].astype(float).round(4).to_dict()
"""),
("md", r"""
**What we found.** Tables is the only sub-category that loses money overall: $757K of revenue, a $64K loss (-8.5% margin) and the highest average discount of any sub-category (29%). Chairs, Machines and Storage sell a lot but earn below-average margins (7.6-9.6%). Copiers, Accessories and Paper combine solid revenue with margins of 17-24%. **What next:** Section 12.5 checks whether the Tables loss disappears when discounts are low.
"""),
("md", "### 10.5 Discount impact (Q3)"),
("code", r"""
bands = df.groupby("Discount Band", observed=True).agg(lines=("Sales", "size"), revenue=("Sales", "sum"),
                                                       profit=("Profit", "sum"), loss_share=("Is Loss", "mean"))
bands["margin"] = bands["profit"] / bands["revenue"]
display(bands)

fig, axes = plt.subplots(1, 2, figsize=(13, 4))
axes[0].bar(bands.index.astype(str), bands["margin"], color=[RED if m < 0 else BLUE for m in bands["margin"]], width=0.6)
percent_axis(axes[0]); axes[0].axhline(0, color=TEXT_2, lw=0.8)
axes[0].set_title("Profit margin by discount band"); axes[0].set_xlabel("Discount")
axes[1].bar(bands.index.astype(str), bands["loss_share"], color=PALETTE[0], width=0.6)
percent_axis(axes[1]); axes[1].set_title("Share of order lines sold at a loss"); axes[1].set_xlabel("Discount")
for ax, col in [(axes[0], "margin"), (axes[1], "loss_share")]:
    ax.grid(axis="x", visible=False)
    for x, v in zip(bands.index.astype(str), bands[col]):
        ax.text(x, v, f"{v:.0%}", ha="center", va="bottom" if v >= 0 else "top", fontsize=9, color=TEXT)
subtitle(axes[0], "Margins turn negative once discounts exceed 20%")
savefig(fig, "05_discount_impact")
METRICS["discount_bands"] = bands[["lines", "revenue", "profit", "margin", "loss_share"]].astype(float).round(4).to_dict(orient="index")
"""),
("md", r"""
**What we found.** Undiscounted lines earn a 25.3% margin and never lose money. Margin falls with every discount band: 17.2% at 1-10%, 9.9% at 11-20%, then negative from 21-30% (-5.5%) onward, reaching -111% above 50%. Above 30% discount, 87-100% of lines lose money. **Caution:** discounts are not randomly assigned (some products are discounted because they sell slowly), so this is an association. Section 12.5 controls for product mix and market to test whether the pattern survives.
"""),
("md", "### 10.6 Customer behaviour"),
("code", r"""
cust = orders.groupby("customer_key").agg(orders=("Order ID", "size"), revenue=("sales", "sum"), market=("market", "first"))
freq_dist = cust["orders"].clip(upper=8).value_counts().sort_index()
fig, axes = plt.subplots(1, 2, figsize=(13, 4))
axes[0].bar(freq_dist.index.astype(str).str.replace("8", "8+"), freq_dist.values / freq_dist.sum(), color=PALETTE[0], width=0.6)
percent_axis(axes[0]); axes[0].set_title("Orders per customer (2012-2015)"); axes[0].set_xlabel("Orders")
axes[0].grid(axis="x", visible=False)
repeat = cust.assign(repeat=cust["orders"] > 1).groupby("market")["repeat"].mean().sort_values()
axes[1].barh(repeat.index, repeat.values, color=[MARKET_COLORS[m] for m in repeat.index])
percent_axis(axes[1], "x"); axes[1].set_title("Customers with more than one order")
axes[1].grid(axis="y", visible=False)
for y, v in zip(repeat.index, repeat.values):
    axes[1].text(v, y, f" {v:.0%}", va="center", fontsize=9, color=TEXT)
subtitle(axes[0], f"{(cust['orders'] == 1).mean():.0%} of customer accounts ordered only once")
savefig(fig, "06_customer_frequency")
METRICS["customers"] = {"one_order_share": float((cust["orders"] == 1).mean()),
                        "repeat_rate": float((cust["orders"] > 1).mean()),
                        "repeat_rate_by_market": repeat.round(4).to_dict()}
print(METRICS["customers"])
"""),
("md", r"""
**What we found.** 70% of customer accounts placed a single order in four years. USCA is the exception, with 82% of accounts ordering again, against 10-32% elsewhere. Part of this gap is how the synthetic data was generated (USCA reuses ~800 customers; other markets spread the same names over many countries), so cross-market retention comparisons should be read with care. Within each market the segment split (Consumer, Corporate, Home Office) barely changes repeat rates (SQL 10).
"""),
("md", "### 10.7 Shipping performance (Q8)"),
("code", r"""
ship = orders.groupby(["ship_mode"]).agg(orders=("Order ID", "size"), avg_days=("shipping_days", "mean"),
                                         min_days=("shipping_days", "min"), max_days=("shipping_days", "max"),
                                         cost_to_revenue=("shipping_cost", "sum"))
ship["cost_to_revenue"] = ship["cost_to_revenue"] / orders.groupby("ship_mode")["sales"].sum()
ship = ship.sort_values("avg_days")
display(ship)
spread = orders.groupby(["market", "ship_mode"])["shipping_days"].mean().unstack()
display(spread.round(2))
fig, ax = plt.subplots(figsize=(8, 3.6))
order_modes = list(ship.index)
sns.boxplot(data=orders, x="shipping_days", y="ship_mode", order=order_modes, color=PALETTE[0], width=0.5,
            fliersize=0, ax=ax, boxprops={"alpha": 0.6})
ax.set_xlabel("Days from order to shipment"); ax.set_ylabel("")
ax.set_title("Shipping time by ship mode")
subtitle(ax, "Each mode ships within a fixed window; markets differ by less than 0.1 day")
savefig(fig, "07_shipping_days")
METRICS["shipping"] = {"avg_days_by_mode": ship["avg_days"].round(3).to_dict(),
                       "max_market_spread_days": float((spread.max() - spread.min()).max())}
"""),
("md", r"""
**What we found.** Shipping time is determined almost entirely by ship mode: Same Day ships in 0-1 days, First Class in 1-3, Second Class in 2-5 and Standard Class in 4-7, and the average for a given mode differs by less than 0.1 day between markets. Same Day and First Class cost about 17% of order revenue in shipping versus about 8% for Standard Class. **Why it matters:** there is no late-delivery problem to diagnose in this data (there is no promised delivery date), so the shipping lever is **cost**: premium modes should be reserved for orders whose margin can absorb them.
"""),
("md", "### 10.8 Pareto analysis"),
("code", r"""
p_cust = pareto(df, "Customer Key")
p_prod = pareto(df, "Product ID")
fig, ax = plt.subplots(figsize=(7.5, 4.5))
ax.plot(p_cust["cum_entity_share"], p_cust["cum_value_share"], color=PALETTE[0], label="Customers")
ax.plot(p_prod["cum_entity_share"], p_prod["cum_value_share"], color=PALETTE[1], label="Products")
ax.plot([0, 1], [0, 1], color=NEUTRAL, lw=1, ls="--", label="Equal contribution")
ax.axvline(0.2, color=TEXT_2, lw=0.8, ls=":")
percent_axis(ax); percent_axis(ax, "x")
ax.set_xlabel("Share of customers / products (largest first)"); ax.set_ylabel("Share of revenue")
ax.set_title("Revenue concentration (Pareto curves)")
top_c, top_p = share_of_top(p_cust), share_of_top(p_prod)
subtitle(ax, f"Top 20% of customers = {top_c:.0%} of revenue; top 20% of products = {top_p:.0%}")
ax.legend(loc="lower right")
savefig(fig, "08_pareto")
METRICS["pareto"] = {"top20_customers_revenue_share": top_c, "top20_products_revenue_share": top_p}
"""),
("md", r"""
**What we found.** Revenue is concentrated but not extremely so: the top 20% of customer accounts produce 66% of revenue and the top 20% of products produce 70%. This supports a focused key-account and core-assortment strategy (see ABC analysis in 12.4).
"""),
("md", "### 10.9 Loss-making products and sources of loss (Q2, Q6)"),
("code", r"""
loss = loss_drivers(df)
METRICS["losses"] = loss
print(json.dumps(loss, indent=2))
prod = df.groupby(["Product Name", "Sub-Category"]).agg(revenue=("Sales", "sum"), profit=("Profit", "sum"),
                                                       avg_discount=("Discount", "mean"), lines=("Row ID", "size"))
worst = prod.sort_values("profit").head(10).reset_index()
display(worst)
save_table(worst, "top10_loss_making_products")
"""),
("md", r"""
**What we found.** 24.5% of order lines lose money, and together they give away $0.92M of profit. Lines discounted above 30% are only 20% of all lines but account for 88% of the total loss. By sub-category, Tables, Bookcases, Phones, Chairs and Machines generate over half of all losses. The ten worst products are mostly high-ticket furniture and machines sold at deep discounts. **What next:** a discount cap is the most direct lever (Recommendation 1).
"""),
("md", "### 10.10 Country view (interactive map)"),
("code", r"""
import plotly.express as px
import plotly.io as pio
pio.renderers.default = "notebook_connected"
country = df.groupby("Country").agg(revenue=("Sales", "sum"), profit=("Profit", "sum"), avg_discount=("Discount", "mean")).reset_index()
country["margin"] = country["profit"] / country["revenue"]
country.to_csv(OUT / "tables" / "country_performance.csv", index=False)
fig_map = px.choropleth(country, locations="Country", locationmode="country names", color="margin",
                        hover_data={"revenue": ":,.0f", "profit": ":,.0f", "margin": ":.1%"},
                        color_continuous_scale=["#c42b2c", "#ec4647", "#efefef", "#257de0", "#0f4a96"],
                        color_continuous_midpoint=0, title="Profit margin by country")
fig_map.update_layout(margin=dict(l=0, r=0, t=40, b=0), height=420)
fig_map.show()

top = country.sort_values("revenue", ascending=False).head(12).sort_values("revenue")
fig, ax = plt.subplots(figsize=(9, 4.6))
ax.barh(top["Country"], top["revenue"], color=[RED if m < 0 else BLUE for m in top["margin"]])
for y, v, m in zip(top["Country"], top["revenue"], top["margin"]):
    ax.text(v, y, f" margin {m:.1%}", va="center", fontsize=8.5, color=TEXT)
money_axis(ax, "x"); ax.grid(axis="y", visible=False)
ax.set_title("Top 12 countries by revenue")
subtitle(ax, "Margin labels at bar ends; all 12 largest countries are profitable")
savefig(fig, "09_top_countries")
loss_countries = country[(country["profit"] < 0)].sort_values("profit").head(5)
display(loss_countries)
is_loss = country["profit"] < 0
print(f"Average discount: loss-making countries {country.loc[is_loss, 'avg_discount'].mean():.1%}, "
      f"profitable countries {country.loc[~is_loss, 'avg_discount'].mean():.1%}")
METRICS["countries"] = {"loss_making_countries": int(is_loss.sum()),
                        "loss_countries_revenue_share": float(country.loc[is_loss, "revenue"].sum() / country["revenue"].sum()),
                        "avg_discount_loss_countries": float(country.loc[is_loss, "avg_discount"].mean()),
                        "avg_discount_profitable_countries": float(country.loc[~is_loss, "avg_discount"].mean()),
                        "largest_loss_countries": loss_countries.set_index("Country")["profit"].round(0).to_dict()}
"""),
("md", r"""
**What we found.** All 12 largest countries are profitable. 31 smaller countries lose money overall (9% of revenue); the largest losses are Turkey (-$98K on $109K of sales), Nigeria (-$81K) and the Netherlands (-$41K). The difference is striking: loss-making countries give an average discount of 49%, profitable countries 1.4% (simple average of country means). In this dataset discount policy is set largely at country level, so the geographic view and the discount finding are the same story. **What next:** country-level discount rules (Recommendation 2) target the problem directly.
"""),
("md", r"""
### 10.11 Re-testing the original report's insights

**What:** the original Power BI write-up (`docs/powerbi_report_vi.md`) states 16 checkable insights. Each is recomputed here on the cleaned data, per customer account where customers are counted.
"""),
("code", r"""
claims = retest_original_claims(df)
display(claims)
save_table(claims, "original_claims_retest")
METRICS["original_claims"] = {"tested": int(len(claims)), "hold": int((claims["Holds"] == "yes").sum()),
                              "do_not_hold": claims.loc[claims["Holds"] == "no", "Original statement"].tolist()}
"""),
("md", r"""
**What we found.** 12 of 16 statements hold, including the headline ones: the segment and category mix, Furniture's 6.9% margin, the Tables loss (-$64K), Copiers and Phones as profit leaders, the Q4 peak, the weak Sunday/Monday order days and the brand ranking (Hon, Canon, Cisco, Hewlett). Four do not hold on this data. White products sell $0.41M, not ~$0.55M. There is no "Central" region outside the US, and within the US the Western US earns most. Furniture discounts are almost identical across segments (Consumer is marginally highest, not Corporate). Orders per customer account are also almost identical across segments (Consumer 1.64, Corporate 1.64, Home Office 1.62), so "Corporate buys most often" is not supported. Everything else from the original report is kept and extended below.
"""),
("md", r"""
### 10.12 Product attributes from the original model: price tier, brand, colour

**What:** the original Power Query step derived `Product Price Tier` (average selling price <= $50 Low, <= $200 Medium, else High), `Brand` and `Color` from the product name, and the Product page charted revenue by brand and colour. Here the same attributes are joined to the cleaned lines and judged on **profit**, not only revenue. The original `Brand` keeps only 22 listed brands; its intermediate step, the first word of the product name, is kept as `BrandFromName` so every product has a maker.
"""),
("code", r"""
dim_prod = dim_product(df)
lines_attr = df.merge(dim_prod[["Product ID", "Product Price Tier", "Brand", "BrandFromName", "Color"]],
                      on="Product ID", how="left")
coverage = pd.Series({
    "Original Brand (22 listed)": lines_attr.loc[lines_attr["Brand"].notna(), "Sales"].sum() / df["Sales"].sum(),
    "Original Color": lines_attr.loc[lines_attr["Color"].notna(), "Sales"].sum() / df["Sales"].sum(),
    "BrandFromName": 1.0,
}, name="share of revenue covered")
display(coverage.round(3).to_frame())

def attr_table(col):
    t = lines_attr.groupby(col).agg(revenue=("Sales", "sum"), profit=("Profit", "sum"),
                                    avg_discount=("Discount", "mean"), lines=("Sales", "size"))
    t["margin"] = t["profit"] / t["revenue"]
    t["revenue_share"] = t["revenue"] / t["revenue"].sum()
    return t.sort_values("revenue", ascending=False)

tiers = attr_table("Product Price Tier").reindex(["Low", "Medium", "High"])
brands = attr_table("BrandFromName")
display(tiers.round(3))
save_table(tiers.reset_index(), "price_tier_profitability")
save_table(brands.reset_index(), "brand_profitability")

big = brands[brands["revenue"] >= 100_000]
loss_brands = big[big["profit"] < 0].sort_values("profit")
display(loss_brands.round(3))
METRICS["product_attributes"] = {
    "brand_revenue_coverage_original": float(coverage.iloc[0]), "color_revenue_coverage_original": float(coverage.iloc[1]),
    "margin_by_price_tier": tiers["margin"].round(4).to_dict(),
    "loss_making_brands_over_100k": loss_brands["profit"].round(0).to_dict(),
    "loss_brand_avg_discount": float(lines_attr[lines_attr["BrandFromName"].isin(loss_brands.index)]["Discount"].mean()),
}

top = big.head(15).sort_values("revenue")
fig, ax = plt.subplots(figsize=(9, 5))
ax.barh(top.index, top["revenue"], color=[RED if m < 0 else BLUE for m in top["margin"]])
for y, v, m in zip(top.index, top["revenue"], top["margin"]):
    ax.text(v, y, f" margin {m:.1%}", va="center", fontsize=8.5, color=TEXT)
money_axis(ax, "x"); ax.grid(axis="y", visible=False)
ax.set_title("Top 15 brands by revenue (brand = first word of product name)")
subtitle(ax, "Same parsing as the original Power Query step; margin labels at bar ends")
savefig(fig, "18_top_brands")
"""),
("md", r"""
**What we found.** The original brand and colour charts describe a minority of the business: the 22 listed brands cover 46% of revenue and parsed colours only 18%, so "revenue by colour" is not a sound basis for decisions. Taking the first word of the name for every product fixes the coverage. The largest brand, Hon (chairs and furniture, $0.49M), earns only 7.4%, while Canon earns 20.4%. On profit, **low-price items earn the best margin** (14.9% vs 10.7-11.0% for Medium and High tiers), and the four brands above $100K of revenue that lose money (Barricks, Bevis, Lesro, Chromcraft) are almost entirely **tables sold at ~30% average discount**. This ties the original report's "Tables lose money" insight to specific suppliers and to the discount finding in section 12.5.
"""),
("md", r"""
### 10.13 The original Power BI report, rebuilt page by page

**What:** every analysis the original report ran is re-run here, in full, on the cleaned data. First all scalar DAX measures of the `.pbix` (46 measures, evaluated per year and for all years, with `Customer ID` as in the original). Then the data behind every visual on the six pages described in the original write-up: Overview, Product, Customer, Geographic, Discount and Operations. The port is checked against the original: the Tables `ASPTD` (Average Sales per Transaction Day) computed from the model data stored in the `.pbix` is $1,309.76, the exact value quoted in the original write-up.

For the customer measures whose DAX returns something other than its name under a year filter (section 11, SQL 11), both values are shown: `(original DAX)` and `(fixed)`.
"""),
("code", r"""
orig_lines = sales_lines(orig_model)
measures = measures_by_year(orig_model)
display(measures.round(4))
save_table(measures.reset_index(names="measure"), "original_measures_by_year")
METRICS["original_measures_all_years"] = {k: (None if pd.isna(v) else float(v))
                                          for k, v in measures["All years"].items()}
"""),
("code", r"""
pages = report_pages(orig_model)
for page, visuals in pages.items():
    display(Markdown(f"#### Original page: {page}"))
    for visual, table in visuals.items():
        display(Markdown(f"**{visual}**"))
        display(table.round(4))
        slug = (page + "_" + visual).lower()
        slug = "".join(ch if ch.isalnum() else "_" for ch in slug).strip("_")
        save_table(table.reset_index(), f"original_page_{slug}")
METRICS["original_pages"] = {page: list(visuals) for page, visuals in pages.items()}
"""),
("code", r"""
ov = pages["Overview"]["Revenue and profit by year-quarter"]
fig, axes = plt.subplots(2, 1, figsize=(10, 6.5), sharex=True, gridspec_kw={"height_ratios": [2, 1]})
x = np.arange(len(ov))
axes[0].bar(x - 0.2, ov["Sales"], width=0.4, color=PALETTE[0], label="Revenue")
axes[0].bar(x + 0.2, ov["Profit"], width=0.4, color=PALETTE[1], label="Profit")
money_axis(axes[0]); axes[0].legend(loc="upper left", frameon=False)
axes[0].set_title("Original Overview page: revenue, profit and margin by year-quarter")
subtitle(axes[0], "Same visual as the original report, split into two panels instead of a dual axis")
axes[1].plot(x, ov["Profit Margin %"], color=PALETTE[2], marker="o", lw=2)
percent_axis(axes[1], decimals=0); axes[1].set_ylabel("Profit margin")
axes[1].set_xticks(x); axes[1].set_xticklabels(ov.index, rotation=60, fontsize=8)
savefig(fig, "19_original_overview_quarters")

prod_lines = pages["Product"]["Profit treemap by product line"].sort_values("Profit")
cust_hist = pages["Customer"]["Customers by average order value (histogram)"]
fig, axes = plt.subplots(1, 2, figsize=(12, 5))
axes[0].barh(prod_lines.index, prod_lines["Profit"], color=[RED if v < 0 else BLUE for v in prod_lines["Profit"]])
money_axis(axes[0], "x"); axes[0].grid(axis="y", visible=False)
axes[0].set_title("Original Product page: profit by product line")
axes[1].bar(cust_hist["bin_from"], cust_hist["customers"], width=np.diff(cust_hist[["bin_from", "bin_to"]], axis=1).ravel() * 0.9,
            align="edge", color=PALETTE[0])
axes[1].xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"${v:,.0f}")); axes[1].set_xlabel("Average order value per Customer ID (top 1% capped)")
axes[1].set_ylabel("Customers")
axes[1].set_title("Original Customer page: average order value")
savefig(fig, "20_original_product_customer")

lvl = pages["Discount"]["Revenue by discount level"].join(pages["Discount"]["Profit margin by discount level"])
dow = pages["Operations"]["Orders by day of week"].reindex(
    ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"])
fig, axes = plt.subplots(1, 3, figsize=(14, 4.2))
axes[0].bar(lvl.index.astype(str), lvl["Sales"], color=PALETTE[0])
money_axis(axes[0]); axes[0].set_xlabel("Discount level (%)"); axes[0].tick_params(axis="x", labelsize=7, rotation=90)
axes[0].set_title("Original Discount page:\nrevenue by discount level")
axes[1].bar(lvl.index.astype(str), lvl["Profit Margin %"], color=[RED if v < 0 else BLUE for v in lvl["Profit Margin %"]])
percent_axis(axes[1]); axes[1].set_xlabel("Discount level (%)"); axes[1].tick_params(axis="x", labelsize=7, rotation=90)
axes[1].set_title("Original Discount page:\nprofit margin by discount level")
axes[2].bar(dow.index.str[:3], dow["share"], color=PALETTE[0])
percent_axis(axes[2]); axes[2].set_title("Original Operations page:\norders by day of week")
savefig(fig, "21_original_discount_operations")
"""),
("md", r"""
**What we found.** Every page of the original report runs end to end on the cleaned data. The headline numbers match the original KPI cards ($12.64M revenue, $1.47M profit, 11.6% margin) and the original `ASPTD` for Tables is reproduced to the cent. What changes after cleaning: the Operations page's late-shipment rate drops from 0.21% to 0% (it measured date errors), Monday has only 1.9% of orders (the original write-up grouped it with Sunday's 9.1%), and the customer-measure fixes of section 11 apply. The original's combined revenue/profit/margin chart used two y-axes; here it is split into two panels so each scale reads on its own.
"""),
("md", r"""
### 10.14 Why does quarterly margin move? (open question in the original report)

**What:** the original write-up noted that margin "fluctuates strongly by quarter and does not track revenue", and suggested product mix, promotions or variable costs as possible causes without testing them. Here each quarter's gap to the 2012-2015 margin is split exactly into a **mix effect** (selling more of high- or low-margin product lines) and a **rate effect** (earning more or less within the same lines), and compared with the quarter's effective discount.
"""),
("code", r"""
drivers = margin_drivers(orig_lines)
display(drivers.round(4))
save_table(drivers.reset_index(), "quarterly_margin_drivers")
corr_rev = float(drivers["margin"].corr(drivers["revenue"]))
corr_disc = float(drivers["margin"].corr(drivers["effective_discount"]))
METRICS["quarterly_margin"] = {
    "min": float(drivers["margin"].min()), "max": float(drivers["margin"].max()),
    "corr_with_revenue": corr_rev, "corr_with_effective_discount": corr_disc,
    "mean_abs_mix_effect": float(drivers["mix_effect"].abs().mean()),
    "mean_abs_rate_effect": float(drivers["rate_effect"].abs().mean()),
}
print(METRICS["quarterly_margin"])

fig, ax = plt.subplots(figsize=(10, 4.2))
x = np.arange(len(drivers))
ax.bar(x - 0.2, drivers["mix_effect"], width=0.4, color=PALETTE[0], label="Mix effect")
ax.bar(x + 0.2, drivers["rate_effect"], width=0.4, color=PALETTE[1], label="Rate effect (within product line)")
ax.axhline(0, color=TEXT, lw=0.8)
ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v * 100:+.1f} pp"))
ax.set_xticks(x); ax.set_xticklabels(drivers.index, rotation=60, fontsize=8)
ax.legend(frameon=False, loc="upper left")
ax.set_title("Quarterly margin gap to the 2012-2015 average, split into mix and rate")
subtitle(ax, f"Rate dominates; quarterly margin vs effective discount r = {corr_disc:.2f}, vs revenue r = {corr_rev:.2f}")
savefig(fig, "22_quarterly_margin_drivers")
"""),
("md", r"""
**What we found.** The original observation holds: quarterly margin ranges from 10.2% to 13.1% and is barely related to revenue (r = 0.20). The test settles the open question. Product mix explains little (average 0.3 percentage points per quarter); almost all of the movement is the **rate effect** (0.9 points), i.e. how much each product line earns in that quarter, and it moves with discounting: quarters with a higher effective discount have lower margins (r = -0.70 over 16 quarters). Of the original's three candidate causes, promotions are supported, mix is not, and variable costs cannot be tested (no cost data). This is an association across 16 quarters, not a causal estimate.
"""),
# =============================================================== 11 SQL
("md", r"""
## 11. SQL Analysis (DuckDB)

**What:** the same cleaned table is loaded into an in-memory DuckDB database as `sales`, and eleven reusable queries from `sql/` are executed (the eleventh rebuilds the original report's customer DAX measures). **Why:** most analytics teams work in SQL; these queries can run unchanged against a warehouse table with the same columns.

Techniques used: CTEs, `RANK`/`DENSE_RANK`/`ROW_NUMBER`, running totals (`SUM ... OVER (PARTITION BY ... ORDER BY ...)`), 3-month moving average (`ROWS BETWEEN 2 PRECEDING`), MoM/YoY growth with `LAG`, `PERCENT_RANK`, `QUANTILE_CONT`, customer lifetime value and cohort retention.
"""),
("code", r"""
con = connect(df)
sql_results = {}
for name, query in SQL_QUERIES.items():
    result = run_query(con, query)
    sql_results[name] = result
    result.to_csv(OUT / "tables" / f"sql_{name}.csv", index=False)
    if REPORTS:
        result.to_csv(REPORTS / "metrics" / f"sql_{name}.csv", index=False)
    display(Markdown(f"**{name}** - {describe(query)}  \n`{len(result):,} rows`"))
    display(result.head(8))
"""),
("md", r"""
**Reading the SQL results.**

* **01 / 03:** revenue grew 18.5%, 27.2% and 26.3% year over year (2013-2015). Monthly MoM growth is volatile because of seasonality, which is why YoY and the 3-month moving average are the better trend signals.
* **02:** confirms the market ranking: Asia Pacific is #1 by revenue but #5 by margin.
* **04:** the top-revenue products are not always the most profitable: the #2 Office Supplies product (Hoover Stove, White) loses money, while the #5 Technology product (a Canon copier) earns a 41% margin.
* **05:** Tables combine revenue rank 8 with the lowest margin and 58% of their lines sold at a loss.
* **07:** the most valuable account (Sean Miller, USCA) is unprofitable over its lifetime, a reminder that revenue-based CLV can reward heavy discounting.
* **08:** only 19-24% of a yearly cohort buys again in the following year (chart below).
* **09:** shipping time is fixed per ship mode in every market; cost-to-revenue is what differs.
* **11:** the original report's customer measures in SQL. In the `.pbix`, `FirstOrderDate` is a measure whose `ALLEXCEPT(DimCustomer, ...)` does not clear the date filter, so under a year filter it returns the first order *in that year*. As a result `New Customers Count` returns all active customers (7,014 accounts in 2015, of which 4,206 are really new) and `Retained Customers Count` returns customers who did *not* buy (8,693 vs 2,808 who came back). The SQL gives both the original behaviour (`*_original_dax`) and the intended definitions; new customers bring 50% of 2015 revenue.
"""),
("code", r"""
cohort = sql_results["08_cohort_retention"].pivot(index="cohort_year", columns="years_since_first", values="retention_rate")
cohort = cohort.drop(columns=0).dropna(how="all")
fig, ax = plt.subplots(figsize=(6.5, 3.6))
sns.heatmap(cohort, annot=True, fmt=".0%", cmap=SEQUENTIAL, vmin=0, vmax=0.5, cbar=False, ax=ax,
            linewidths=2, linecolor="white")
ax.set_xlabel("Years since first order"); ax.set_ylabel("First-order year")
ax.set_title("Yearly cohort retention (SQL 08)")
subtitle(ax, "Share of each cohort that ordered again N years later (year 0 = 100% omitted)")
savefig(fig, "10_cohort_retention_yearly")
METRICS["retention"] = {"year1_retention_by_cohort": cohort[1].dropna().round(4).to_dict(),
                        "repeat_within_365_days": repeat_rate_within(df, 365)}
print(METRICS["retention"])
"""),
# =============================================================== 12 advanced
("md", r"""
## 12. Advanced Analytics

### 12.1 RFM analysis (rule-based segmentation)

**What:** for each customer account compute **Recency** (days since last order, measured from 2016-01-01), **Frequency** (distinct orders) and **Monetary** value (revenue). R and M are scored 1-5 by quintile. F uses fixed bins (1, 2, 3, 4-5, 6+ orders) because 70% of accounts have exactly one order, so quintiles would be arbitrary ties. Scores are then mapped to six named segments with transparent rules (see `rfm_segment()`).
"""),
("code", r"""
rfm = add_rfm_scores(rfm_table(df))
seg_summary = rfm.groupby("RFM Segment").agg(customers=("recency", "size"), median_recency=("recency", "median"),
                                              avg_orders=("frequency", "mean"), revenue=("monetary", "sum"),
                                              profit=("profit", "sum"))
seg_summary["customer_share"] = seg_summary["customers"] / seg_summary["customers"].sum()
seg_summary["revenue_share"] = seg_summary["revenue"] / seg_summary["revenue"].sum()
seg_summary = seg_summary.reindex([s for s in SEGMENT_ORDER if s in seg_summary.index])
display(seg_summary)
save_table(seg_summary.reset_index(), "rfm_segments")
rfm.reset_index().to_csv(OUT / "tables" / "customer_rfm_scores.csv", index=False)

fig, ax = plt.subplots(figsize=(9, 4))
y = np.arange(len(seg_summary))
ax.barh(y - 0.2, seg_summary["customer_share"], height=0.38, color=NEUTRAL, label="Share of customers")
ax.barh(y + 0.2, seg_summary["revenue_share"], height=0.38, color=PALETTE[0], label="Share of revenue")
ax.set_yticks(y, seg_summary.index); ax.invert_yaxis()
percent_axis(ax, "x"); ax.grid(axis="y", visible=False)
ax.legend(loc="lower right")
ax.set_title("RFM segments: customers vs revenue")
champ = seg_summary.loc["Champions"]
subtitle(ax, f"Champions are {champ['customer_share']:.0%} of customers but {champ['revenue_share']:.0%} of revenue")
savefig(fig, "11_rfm_segments")
METRICS["rfm"] = seg_summary[["customers", "customer_share", "revenue_share", "median_recency", "avg_orders"]].astype(float).round(4).to_dict(orient="index")
"""),
("md", r"""
**What we found.** Champions (recent, 3+ orders, top-40% spend) are 8.7% of accounts but 29% of revenue. **At Risk** accounts (high past value, no order for about 2+ years) still represent 23% of historical revenue, the largest pool that a win-back campaign could target. Hibernating accounts are 27% of customers but only 6% of revenue and should get low-cost, automated contact only.
"""),
("md", r"""
### 12.2 K-Means clustering and comparison with RFM

**What:** cluster the same three behaviours with K-Means. Frequency and Monetary are log-transformed (they are heavily right-skewed) and all features are standardised so no feature dominates the distance. **How k is chosen:** the elbow curve and the silhouette score are computed for k = 2..8; k is the highest-silhouette value in 3..6, because k = 2 only separates active from lapsed customers and is too coarse to act on. Silhouette is computed on a fixed random sample of 5,000 customers for speed.
"""),
("code", r"""
X = clustering_features(rfm)
k_eval = evaluate_k(X)
best_k = choose_k(k_eval)
display(k_eval)
fig, axes = plt.subplots(1, 2, figsize=(12, 3.8))
axes[0].plot(k_eval["k"], k_eval["inertia"], marker="o", color=PALETTE[0])
axes[0].set_title("Elbow: within-cluster sum of squares"); axes[0].set_xlabel("k")
axes[1].plot(k_eval["k"], k_eval["silhouette"], marker="o", color=PALETTE[0])
axes[1].scatter([best_k], k_eval.set_index("k").loc[[best_k], "silhouette"], s=120, color=PALETTE[1], zorder=3, label=f"chosen k = {best_k}")
axes[1].set_title("Silhouette score (higher is better)"); axes[1].set_xlabel("k"); axes[1].legend()
savefig(fig, "12_kmeans_model_selection")

labels = fit_kmeans(X, best_k)
rfm["Cluster"] = labels
profile = describe_clusters(rfm.drop(columns="Cluster"), labels)
display(profile)
save_table(profile.reset_index(), "kmeans_cluster_profiles")
METRICS["kmeans"] = {"k": best_k, "silhouette": float(k_eval.set_index("k").loc[best_k, "silhouette"]),
                     "profiles": profile[["customers", "median_recency", "mean_frequency", "median_monetary",
                                          "revenue_share", "profit_share", "persona"]].round(4).to_dict(orient="index")}
"""),
("code", r"""
coords, var_ratio = pca_2d(X)
fig, ax = plt.subplots(figsize=(8, 5.5))
rng = np.random.default_rng(SEED)
idx = rng.choice(len(coords), size=min(6000, len(coords)), replace=False)
for i, c in enumerate(profile.index):
    mask = labels[idx] == c
    ax.scatter(coords[idx][mask, 0], coords[idx][mask, 1], s=10, alpha=0.5, color=PALETTE[i],
               label=f"Cluster {c}: {profile.loc[c, 'persona']}", edgecolors="none")
ax.set_xlabel(f"PC1 ({var_ratio[0]:.0%} of variance)"); ax.set_ylabel(f"PC2 ({var_ratio[1]:.0%} of variance)")
ax.set_title("Customer clusters in PCA space")
subtitle(ax, "Random sample of 6,000 customers; PCA is used for display only")
ax.legend(loc="best", markerscale=2)
savefig(fig, "13_kmeans_pca")

crosstab, ari = compare_segmentations(rfm["RFM Segment"], labels)
display(crosstab)
print(f"Adjusted Rand Index between RFM segments and K-Means clusters: {ari:.3f}")
METRICS["kmeans"]["adjusted_rand_index_vs_rfm"] = ari
METRICS["kmeans"]["pca_variance_explained"] = [float(v) for v in var_ratio]
fig, ax = plt.subplots(figsize=(6.5, 4))
sns.heatmap(crosstab.div(crosstab.sum(axis=1), axis=0), annot=True, fmt=".0%", cmap=SEQUENTIAL, cbar=False,
            linewidths=2, linecolor="white", ax=ax)
ax.set_title("Where each RFM segment lands in K-Means")
subtitle(ax, f"Row percentages; Adjusted Rand Index = {ari:.2f}")
savefig(fig, "14_rfm_vs_kmeans")
"""),
("md", r"""
**What we found.** The silhouette score is highest for k = 2 (0.37) and, within the actionable range, for **k = 3 (0.35)**, so the data supports a few broad groups rather than many fine segments. The three clusters are:

| Cluster persona | Customers | Revenue share | Profit share |
|---|---|---|---|
| Active high-spend repeat buyers | 3,465 (22%) | 56% | 62% |
| Active mid-spend one-off buyers | 7,238 (46%) | 24% | 20% |
| Lapsed mid-spend one-off buyers | 5,004 (32%) | 20% | 18% |

**RFM vs K-Means.** The two methods agree on the extremes: every Champion and Loyal account falls in the high-value cluster, and 83% of Hibernating accounts fall in the lapsed cluster. They disagree in the middle (Adjusted Rand Index 0.49): "Promising High-Value" accounts are split, because K-Means weighs frequency more than a one-time large purchase. **Which to use:** RFM rules are easier to explain to a marketing team and stable over time; K-Means is useful to check that the rule thresholds match natural groupings. Using RFM for campaigns and K-Means as a validation tool is a reasonable split.
"""),
("md", r"""
**The original report's segments.** The original Power BI model already segmented customers with a hand-tuned DAX rule (`DimCustomer[CustomerSegment]`: New, Lost, Champions, Cannot Lose Them, At Risk, Loyal, Hibernating). `customer_segment()` ports it with the same thresholds. Below it is run per customer account (`Customer Key`) and compared with RFM and K-Means.
"""),
("code", r"""
rfm["Original Segment"] = customer_segment(df, "Customer Key").reindex(rfm.index)
orig_counts = rfm["Original Segment"].value_counts()
display(orig_counts.to_frame("customers"))
ari_orig_rfm = float(adjusted_rand_score(rfm["Original Segment"], rfm["RFM Segment"]))
ari_orig_km = float(adjusted_rand_score(rfm["Original Segment"], labels))
display(pd.crosstab(rfm["Original Segment"], rfm["RFM Segment"]).reindex(columns=[s for s in SEGMENT_ORDER if s in set(rfm["RFM Segment"])]))
print(f"Adjusted Rand Index: original rule vs RFM {ari_orig_rfm:.3f}, original rule vs K-Means {ari_orig_km:.3f}")
METRICS["original_segments"] = {"counts": {k: int(v) for k, v in orig_counts.items()},
                                "ari_vs_rfm": ari_orig_rfm, "ari_vs_kmeans": ari_orig_km}
"""),
("md", r"""
**What we found.** Per customer account, the original rule puts 33% of accounts in New, 30% in Lost, 22% in Hibernating and 13% in Loyal, but only 40 accounts in Champions and 25 in Cannot Lose Them. Its top tiers need at least 6 orders, $5,500 of revenue and a purchase in the last 45 days, which almost no account meets, so the report's two most valuable segments are nearly empty. (Keyed on the raw Customer ID, as in the original report, the same rule finds a single Champion, because US customers are split across regional IDs.) The rule agrees more with K-Means (Adjusted Rand Index 0.55) than with the quintile-based RFM segments (0.40). **Upgrade decision:** keep the original segment names the business already uses, but set the thresholds from the data (RFM quintiles) and use K-Means as a check, instead of fixed hand-picked numbers.
"""),
("md", "### 12.3 Quarterly cohort retention (Q7)"),
("code", r"""
cq = cohort_matrix(df, "Q")
cq.index = cq.index.astype(str)
fig, ax = plt.subplots(figsize=(12, 6))
sns.heatmap(cq.iloc[:, 1:], annot=True, fmt=".0%", cmap=SEQUENTIAL, vmin=0, vmax=0.2, cbar_kws={"format": "%.2f", "shrink": 0.6},
            linewidths=1, linecolor="white", annot_kws={"fontsize": 7.5}, ax=ax)
ax.set_xlabel("Quarters since first order"); ax.set_ylabel("Acquisition quarter")
ax.set_title("Quarterly cohort retention")
subtitle(ax, "Share of each acquisition cohort ordering again N quarters later (quarter 0 = 100% omitted)")
savefig(fig, "15_cohort_retention_quarterly")
q1 = cq[1].dropna()
METRICS["retention"]["quarter1_retention_mean"] = float(q1.mean())
print(f"Average next-quarter retention: {q1.mean():.1%} (range {q1.min():.1%}-{q1.max():.1%})")
"""),
("md", r"""
**What we found.** On average only 5.5% of a quarterly cohort orders again in the next quarter, and just 19% of customer accounts place a second order within 365 days of their first. Retention does not decay to zero, though: in the yearly view the 2012 cohort shows 24-32% activity in each later year, so a stable core keeps coming back. **Why it matters:** with 70% one-time accounts, even a small improvement in second-order conversion compounds. The highest-leverage moment is the first 90 days after the first purchase (Recommendation 3).
"""),
("md", "### 12.4 ABC product analysis"),
("code", r"""
abc = abc_classes(df)
abc_sum = abc_summary(abc)
display(abc_sum)
save_table(abc_sum.reset_index(), "abc_summary")
METRICS["abc"] = abc_sum[["products", "product_share", "revenue_share", "profit_share", "margin", "loss_making_products"]].astype(float).round(4).to_dict(orient="index")
"""),
("md", r"""
**What we found.** 1,066 products (28% of the catalogue) produce 80% of revenue and 79% of profit (class A). Class C is 46% of products but only 5% of revenue. Interestingly, class C has the highest margin (16.1%), so the long tail is small but not unprofitable; the problem products are the 222 loss-making items inside class A, which are large enough to matter. **Inventory implication:** prioritise availability of class A and review pricing of loss-making A items before pruning the tail.
"""),
("md", r"""
### 12.5 Discount sensitivity (Q3, Q6)

**What:** two checks of the discount-margin relationship that go beyond the overall averages in 10.5.

1. **Within sub-category:** margin by discount band for each sub-category, and the first band at which the sub-category's aggregate margin turns negative.
2. **Regression with controls:** line-level profit margin on discount, with sub-category and market fixed effects and robust (HC1) standard errors. This removes differences in product mix and market, but discounts are still not randomly assigned, so the coefficient remains an association.
"""),
("code", r"""
sens = discount_sensitivity(df)
heat = sens.pivot(index="Sub-Category", columns="Discount Band", values="margin")
heat = heat.loc[heat["0%"].sort_values().index] if "0%" in heat else heat
fig, ax = plt.subplots(figsize=(9, 6.5))
sns.heatmap(heat, annot=True, fmt=".0%", cmap=DIVERGING, center=0, vmin=-1, vmax=1, linewidths=1.5, linecolor="white",
            cbar_kws={"format": "%.1f", "shrink": 0.6}, ax=ax, annot_kws={"fontsize": 8})
ax.set_title("Profit margin by sub-category and discount band")
subtitle(ax, "Every sub-category is profitable without discount; margins turn red between 11% and 50% discount")
ax.set_xlabel("Discount band"); ax.set_ylabel("")
savefig(fig, "16_discount_heatmap")
breakeven = breakeven_discount(sens)
display(breakeven)
save_table(breakeven, "discount_breakeven_by_subcategory")
reg = discount_regression(df)
print(f"Margin change per +10 percentage points of discount: {reg['coef'] / 10:.3f} "
      f"(95% CI {reg['ci_low'] / 10:.3f} to {reg['ci_high'] / 10:.3f}), R^2 = {reg['r2']:.2f}, n = {reg['n']:,}")
METRICS["discount_regression"] = reg
METRICS["breakeven"] = breakeven.set_index("Sub-Category")["first_loss_band"].to_dict()
"""),
("md", r"""
**What we found.** Every sub-category, including Tables, earns a 21-32% margin when sold without discount, so the Tables loss is a discounting problem, not a product that is unprofitable by nature. For most sub-categories the aggregate margin turns negative in the 21-30% or 31-50% band; Supplies already loses money at 11-20%. After controlling for sub-category and market, each additional 10 percentage points of discount is associated with a 18.6-point lower profit margin (95% CI -18.8 to -18.4). The relationship is strong and consistent, but because this is a synthetic dataset in which profit is likely generated from the discount, the size of the effect should not be transferred to a real business without an experiment.
"""),
("md", "### 12.6 Market basket analysis"),
("code", r"""
rules = basket_rules(df, "Sub-Category")
n_baskets = int(rules["baskets"].iloc[0]) if len(rules) else 0
print(f"Multi-item orders analysed: {n_baskets:,} of {df['Order ID'].nunique():,}")
display(rules.head(10))
save_table(rules, "basket_rules_subcategory")
METRICS["basket"] = {"multi_item_orders": n_baskets, "rules": int(len(rules)),
                     "max_lift": float(rules["lift"].max()) if len(rules) else None}
"""),
("md", r"""
**What we found.** 12,237 orders contain at least two sub-categories. The strongest pair rule has a lift of only 1.05 (Appliances and Paper), meaning sub-categories co-occur almost exactly as often as chance predicts. **Conclusion:** there is no meaningful cross-sell signal at sub-category level in this dataset, so bundle recommendations would not be evidence-based. This is reported as a negative result rather than forced into a recommendation.
"""),
# =============================================================== 13-14 forecasting
("md", r"""
## 13. Modeling: Monthly Revenue Forecast (Q9)

**What:** forecast monthly revenue 1-3 months ahead. **Why:** Section 10.2 showed strong seasonality and steady growth, which simple, explainable models can capture.

**Models compared:** naive (last month), seasonal naive (same month last year), seasonal naive scaled by trailing 12-month growth, log-linear regression with trend and month dummies, and damped Holt-Winters with multiplicative seasonality.

**Leakage-free evaluation:** a rolling origin moves month by month; at each origin a model sees only the past (at least 24 months) and forecasts the next three. The best model is **selected on 2014** forecasts and **reported on 2015**, which plays no part in the choice. Metric: WAPE = total absolute error / total actual revenue.
"""),
("code", r"""
y = monthly_series(df)
fc = evaluate(y)
display(fc["table"])
print(json.dumps(fc["summary"], indent=2))
save_table(fc["table"].reset_index(), "forecast_model_comparison")
fc["forecast"].round(0).to_csv(OUT / "tables" / "forecast_next_6_months.csv", index=False)
METRICS["forecast"] = fc["summary"]
"""),
("code", r"""
bt = fc["backtest"]
best = fc["summary"]["selected_model"]
one_step = bt[(bt["model"] == best) & (bt["h"] == 1)].set_index("month")["forecast"]
future = fc["forecast"].set_index("month")
fig, ax = plt.subplots(figsize=(12, 4.2))
ax.plot(y.index, y.values, color=TEXT_2, lw=1.6, label="Actual revenue")
ax.plot(one_step.index, one_step.values, color=PALETTE[0], lw=2, label=f"1-month-ahead backtest: {best}")
ax.plot(future.index, future["forecast"], color=PALETTE[1], lw=2, ls="--", label="Forecast (refit on all data)")
ax.fill_between(future.index, future["low_80"], future["high_80"], color=PALETTE[1], alpha=0.15, label="80% range")
ax.axvspan(pd.Timestamp("2015-01-01"), pd.Timestamp("2015-12-01"), color=GRID, alpha=0.5, lw=0)
ax.text(pd.Timestamp("2015-01-15"), y.max() * 1.02, "2015: held-out test year", fontsize=9, color=TEXT_2)
money_axis(ax); ax.legend(loc="upper left", fontsize=8.5)
ax.set_title("Monthly revenue: backtest and 6-month forecast")
subtitle(ax, f"Selected on 2014; 2015 test WAPE {fc['summary']['wape_test']:.1%} vs {fc['summary']['wape_test_seasonal_naive']:.1%} for seasonal naive")
savefig(fig, "17_forecast")
"""),
("md", r"""
## 14. Model Evaluation

**What we found.** "Seasonal naive + growth" had the lowest error on the 2014 selection year (WAPE 10.7%) and scored **11.9% WAPE on the untouched 2015 test year**, against 20.8% for plain seasonal naive and 26.2% for last-month naive. Error barely changes with horizon (11.8%, 12.3%, 11.8% for 1, 2 and 3 months ahead) and the model under-forecast 2015 by about 3%.

**An honest caveat:** the log-linear model would have scored better on 2015 (6.4%), but it was worse on 2014, and picking it after seeing 2015 would be selecting on the test set. Reporting the pre-registered choice is what makes 11.9% a trustworthy estimate.

**Leakage controls:** forecasts at each origin use only data before that origin (unit-tested in `tests/test_forecasting.py` by changing future values and checking that earlier forecasts do not move); no hyper-parameters are tuned on 2015.

**Limits:** 48 monthly points is a short history, the range is derived from backtest errors of one model, and external drivers (promotions, prices, macro conditions) are not modelled. The forecast is a planning baseline, not a commitment.
"""),
# =============================================================== Power BI
("md", r"""
### 14.1 Power BI export (star schema)

**What:** rebuild the original report's model (FactSales plus DimCustomer, DimProduct, DimGeography, DimShipMode, DimOrderPriority and DimDateFull, with the original keys and ETL columns) from the cleaned data, check referential integrity, and export CSVs that can replace the original Excel source of the `.pbix` (see `docs/powerbi_guide.md`). Additions to the original: `DimCustomer[Customer Key]` and a check that no shipping duration is negative. Power BI is **not** needed to run anything in this notebook.
"""),
("code", r"""
star = build_star_schema(df)
issues = check_star_schema(star)
assert not issues, issues
paths = export_star_schema(star, OUT / "powerbi")
display(pd.DataFrame({name: {"rows": len(t), "columns": t.shape[1]} for name, t in star.items()}).T)
assert np.isclose(star["FactSales"]["Sales"].sum(), df["Sales"].sum(), rtol=1e-9)
print("Star schema exported to", OUT / "powerbi")
METRICS["star_schema"] = {name: int(len(t)) for name, t in star.items()}
"""),
# =============================================================== 15-19
("md", "## 15. Key Findings"),
("code", r"""
METRICS["run"] = {"quick_run": QUICK_RUN, "data_file": DATA_PATH.name,
                  "runtime_seconds": round(time.time() - NOTEBOOK_START, 1)}


def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if np.isnan(o) else round(float(o), 6)
    return o


metrics_json = json.dumps(_clean(METRICS), indent=2)
(OUT / "tables" / "key_metrics.json").write_text(metrics_json)
if REPORTS:
    (REPORTS / "metrics" / "key_metrics.json").write_text(metrics_json)
k = METRICS["kpi"]
summary = pd.Series({
    "Revenue 2012-2015": money(k["revenue"]),
    "Profit 2012-2015": money(k["profit"]),
    "Profit margin": f"{k['profit_margin']:.1%}",
    "Revenue CAGR 2012-2015": f"{k['revenue_cagr_2012_2015']:.1%}",
    "Orders / customer accounts": f"{k['orders']:,} / {k['customers']:,}",
    "Loss share from lines discounted >30%": f"{METRICS['losses']['loss_share_from_high_discount']:.0%}",
    "Customers with one order only": f"{METRICS['customers']['one_order_share']:.0%}",
    "Second order within 365 days": f"{METRICS['retention']['repeat_within_365_days']:.0%}",
    "K-Means clusters (silhouette)": f"{METRICS['kmeans']['k']} ({METRICS['kmeans']['silhouette']:.2f})",
    "Forecast WAPE, 2015 test": f"{METRICS['forecast']['wape_test']:.1%}",
    "Runtime (seconds)": METRICS["run"]["runtime_seconds"],
}, name="value")
display(summary.to_frame())
"""),
("md", r"""
1. **Growth is real but margin is flat.** Revenue grew 23.9% per year to $4.30M in 2015, while margin stayed between 11.0% and 12.0%. Growth came from more orders, not better unit economics.
2. **Discounts are the main source of losses.** Lines discounted above 30% are 20% of lines but 88% of the $0.92M given away on loss-making lines. Undiscounted lines earn 25.3%. The pattern holds within every sub-category and after controlling for market.
3. **Tables lose money only because of discounting.** -8.5% margin overall, 29% average discount, but a 23% margin when sold at full price.
4. **Asia Pacific is the largest but least efficient market** (32% of revenue, 10.0% margin, 18% average discount); Europe earns 13.7% with half the discount.
5. **Retention is the biggest growth gap.** 70% of customer accounts ordered once; only 19% place a second order within a year. Champions (8.7% of accounts) produce 29% of revenue, and At Risk accounts hold 23% of historical revenue.
6. **Revenue is concentrated** in the top 20% of customers (66%) and products (70%); 1,066 class-A products produce 80% of revenue.
7. **Shipping time is fixed by ship mode; cost is the lever.** Premium modes cost about 17% of order revenue versus 8% for Standard Class.
8. **No cross-sell signal** exists at sub-category level (max lift 1.05).
9. **Revenue is forecastable** 1-3 months ahead with 11.9% WAPE on a held-out year using a transparent seasonal model.
"""),
("md", r"""
## 16. Business Recommendations

Each recommendation lists the evidence, the assumption it relies on and its main limitation. Expected effects are **not** quantified as revenue gains, because this observational data cannot predict how customers would respond to a policy change.

| # | Recommendation | Evidence | Assumption | Limitation |
|---|---|---|---|---|
| 1 | **Pricing and discount optimisation:** cap standard discounts at 20%; require approval above that; set lower caps for Supplies (loses money from 11-20%) and Tables | Margin negative from the 21-30% band; >30% lines = 88% of losses; pattern holds within sub-categories and after controls | Volume lost by removing deep discounts is smaller than the losses avoided | Association, not causation; test the cap in one market (A/B or staggered roll-out) before scaling |
| 2 | **Regional investment:** review Asia Pacific discount policy before adding investment there; prioritise Europe and USCA for margin-accretive growth; set country-level discount rules for loss-making countries | APAC 10.0% margin with 18% average discount vs Europe 13.7% with 9%; 31 loss-making countries average a 49% discount vs 1.4% for profitable ones | Market differences are driven by controllable policy, not by local price levels | Market-level costs (rent, tax, logistics) are not in the data |
| 3 | **Customer retention:** a second-purchase programme in the first 90 days; a win-back campaign for At Risk accounts; low-cost automation for Hibernating | 70% one-time accounts; 19% second order within 365 days; At Risk = 23% of historical revenue | Some lapsed accounts can be reactivated at a cost below their margin | Synthetic customer structure; campaign response rates unknown, so measure with a holdout group |
| 4 | **Inventory prioritisation:** guarantee availability of class-A products; review pricing of the 222 loss-making A products before pruning the long tail | Class A = 28% of products, 80% of revenue; class C has the highest margin (16.1%) | Stock-outs on A items would lose sales | No stock, lead-time or cost-of-goods data |
| 5 | **Product portfolio:** keep Tables but re-price them, promote high-margin Copiers, Accessories and Paper | Tables earn 23% at full price; Copiers 17%, Paper 24% margin | Demand for Tables is not entirely discount-driven | Competitive prices unknown |
| 6 | **Shipping cost:** reserve Same Day/First Class for orders whose margin covers the ~17% shipping cost ratio, or charge for them | Shipping cost-to-revenue ~17% (premium) vs 8% (Standard) | Customers choosing premium modes accept a surcharge | No promised-date data, so delivery quality cannot be assessed |
| 7 | **Planning:** use the seasonal forecast as the baseline for Q4 inventory and staffing | 34% of revenue in Q4; 11.9% WAPE on held-out 2015 | 2016 follows the 2012-2015 pattern | Short history; no external drivers |
"""),
("md", r"""
## 17. Limitations

* **Synthetic data.** Global Superstore is generated teaching data: customer names repeat across countries, shipping time is a fixed function of ship mode, and profit appears to be computed from the discount. Methods transfer to real data; specific effect sizes do not.
* **Customer definition.** A customer is an account in one country (`Customer Key`); the same person cannot be followed across countries.
* **Observational discount analysis.** Fixed effects reduce confounding by product mix and market, but cannot replace an experiment.
* **No cost or inventory data.** Profit is taken as given; cost of goods, stock levels and marketing spend are not available.
* **Short time series.** 48 months limits forecasting model complexity and the reliability of the 80% range.
* **Imputation.** 10 corrupted numeric cells were rebuilt from medians; their effect on totals is negligible but non-zero.
"""),
("md", r"""
## 18. Future Improvements

* Run a controlled discount-cap experiment and estimate price elasticity per sub-category.
* Add margin-based CLV (e.g. BG/NBD + Gamma-Gamma) for customers with repeat history.
* Forecast at market × category level with hierarchical reconciliation.
* Move the SQL layer into dbt models on a warehouse, with tests on the same validation rules.
* Publish the notebook on Kaggle (it has been run privately on Kaggle; no public link yet).
"""),
("md", r"""
## 19. References

* Global Superstore 2016 sample data, Tableau Software (teaching dataset; "with errors" edition used for data-cleaning practice).
* Hyndman, R.J. & Athanasopoulos, G. *Forecasting: Principles and Practice*, 3rd ed., OTexts, 2021 (rolling-origin evaluation, seasonal naive benchmarks).
* Fader, P., Hardie, B. & Lee, K. "RFM and CLV: Using Iso-Value Curves for Customer Base Analysis", *Journal of Marketing Research*, 2005.
* Rousseeuw, P.J. "Silhouettes: a graphical aid to the interpretation and validation of cluster analysis", *Journal of Computational and Applied Mathematics*, 1987.
* Agrawal, R., Imieliński, T. & Swami, A. "Mining association rules between sets of items in large databases", *SIGMOD*, 1993.
* DuckDB documentation: window functions, https://duckdb.org/docs/sql/functions/window_functions
"""),
]
