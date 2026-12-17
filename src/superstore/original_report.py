"""The original Power BI report, rebuilt page by page and measure by measure.

``original_model.py`` ports the Power Query tables. This module evaluates the
report on top of them:

* ``measures_by_year`` computes every scalar DAX measure of the .pbix for each
  year and for the whole period. For the customer measures whose DAX gives a
  different answer from its name (see ``docs/powerbi_guide.md``), both the value
  the original DAX returns and the intended value are given.
* ``report_pages`` rebuilds the tables behind every visual described in the
  original write-up (``docs/powerbi_report_vi.md``, section 4), page by page.

Inputs are the tables from ``build_original_model`` (FactSales etc.) built from
the cleaned data, so column names follow the original model.
"""

import numpy as np
import pandas as pd


def sales_lines(model: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """FactSales joined to its dimensions, like the report's visuals see it."""
    f = model["FactSales"].copy()
    f["OrderDate"] = pd.to_datetime(f["OrderDateKey"].astype(str), format="%Y%m%d")
    f = f.merge(model["DimProduct"][["Product ID", "Category", "ProductLines", "Product Name",
                                     "Product Price Tier", "Brand", "Color"]], on="Product ID", how="left")
    f = f.merge(model["DimCustomer"][["Customer ID", "Customer Name", "Segment"]], on="Customer ID", how="left")
    f = f.merge(model["DimGeography"][["GeographyKey", "Market", "Region", "Country"]], on="GeographyKey", how="left")
    f = f.merge(model["DimShipMode"], on="ShipModeKey", how="left")
    f["Year"] = f["OrderDate"].dt.year
    f["YearQuarter"] = f["OrderDate"].dt.to_period("Q").astype(str)
    return f


def _top_n(lines: pd.DataFrame, value: str, n: int = 5) -> float:
    """Sales/Profit of Top 5 Products: TOPN over Product Name by the measure, then the measure."""
    by_product = lines.groupby("Product Name")[value].sum()
    return float(by_product.nlargest(n).sum())


def _scalar_measures(lines: pd.DataFrame) -> dict[str, float]:
    revenue = lines["Sales"].sum()
    profit = lines["Profit"].sum()
    orders = lines["Order ID"].nunique()
    customers = lines["Customer ID"].nunique()
    qty = lines["Quantity"].sum()
    original_sales = lines["OriginalSales"].sum()
    daily = lines.groupby("OrderDate")["Sales"].sum()
    return {
        "Revenue": revenue,
        "Total Profit": profit,
        "Total Costs": revenue - profit,
        "Profit Margin %": profit / revenue if revenue else 0.0,
        "Total Shipping Cost": lines["Shipping Cost"].sum(),
        "Total Original Sales": original_sales,
        "Total Discount Amount": original_sales - revenue,
        "Total Orders": orders,
        "Total Quantity Sold": qty,
        "Average Quantity per Order": qty / orders if orders else 0.0,
        "Total Customers": customers,
        "Average Sales per Order": revenue / orders if orders else 0.0,
        "Average Sales per Customer": revenue / customers if customers else 0.0,
        "Profit per Order": profit / orders if orders else 0.0,
        "Profit per Customers": profit / customers if customers else 0.0,
        "Average Shipping Duration Days": lines["ShippingDurationDays"].mean(),
        "Total Late Shipments": int(lines["IsLateShipment"].sum()),
        "Late Shipment Rate %": lines["IsLateShipment"].mean(),
        # AVERAGEX(VALUES(DimDateFull[Date]), [Revenue]): days without sales are BLANK and skipped
        "Average Sales per Transaction Day": daily.mean(),
        "Sales of Top 5 Products": _top_n(lines, "Sales"),
        "Profit of Top 5 Products": _top_n(lines, "Profit"),
    }


def measures_by_year(model: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Every scalar measure of the original report, per year and for all years."""
    lines = sales_lines(model)
    first_year = lines.groupby("Customer ID")["OrderDate"].min().dt.year
    all_customers = len(first_year)
    rows = {}
    for year, part in lines.groupby("Year"):
        m = _scalar_measures(part)
        active = part["Customer ID"].unique()
        new_ids = first_year[first_year == year].index
        is_new = part["Customer ID"].isin(new_ids)
        # original DAX behaviour under a year filter (FirstOrderDate keeps the date filter)
        m["New Customers Count (original DAX)"] = len(active)
        m["Sales from New Customers (original DAX)"] = part["Sales"].sum()
        m["Profit from New Customers (original DAX)"] = part["Profit"].sum()
        m["Retained Customers Count (original DAX)"] = all_customers - len(active)
        # intended definitions
        m["New Customers Count (fixed)"] = len(new_ids)
        m["Sales from New Customers (fixed)"] = part.loc[is_new, "Sales"].sum()
        m["Profit from New Customers (fixed)"] = part.loc[is_new, "Profit"].sum()
        m["Returning Customers (fixed)"] = int(pd.Series(active).map(first_year).lt(year).sum())
        rows[year] = m
    table = pd.DataFrame(rows)
    years = list(table.columns)
    for measure, base in (("Sales", "Revenue"), ("Profit", "Total Profit")):
        sply = pd.Series([np.nan] + list(table.loc[base].iloc[:-1]), index=years)
        table.loc[f"{measure} SPLY"] = sply
        growth = (table.loc[base] - sply) / sply
        table.loc[f"{measure} YoY Growth %"] = growth.fillna(0.0)   # DAX returns 0 when SPLY is blank
    table.loc["Sales YTD (at year end)"] = table.loc["Revenue"]
    table.loc["Current Year Profit"] = table.loc["Total Profit"]
    table.loc["Previous Year Profit"] = table.loc["Profit SPLY"]
    total = _scalar_measures(lines)
    total.update({
        "New Customers Count (original DAX)": all_customers, "New Customers Count (fixed)": all_customers,
        "Sales from New Customers (original DAX)": lines["Sales"].sum(),
        "Sales from New Customers (fixed)": lines["Sales"].sum(),
        "Profit from New Customers (original DAX)": lines["Profit"].sum(),
        "Profit from New Customers (fixed)": lines["Profit"].sum(),
        "Retained Customers Count (original DAX)": 0, "Returning Customers (fixed)": 0,
        "Overall Total Sales - All Time": lines["Sales"].sum(),
    })
    table["All years"] = pd.Series(total)
    table.loc["Overall Total Sales - All Time"] = lines["Sales"].sum()
    return table


def _kpis(grouped) -> pd.DataFrame:
    t = grouped.agg(Sales=("Sales", "sum"), Profit=("Profit", "sum"), Quantity=("Quantity", "sum"),
                    Orders=("Order ID", "nunique"))
    t["Profit Margin %"] = t["Profit"] / t["Sales"]
    return t


def report_pages(model: dict[str, pd.DataFrame]) -> dict[str, dict[str, pd.DataFrame]]:
    """The data behind each visual of the original report, keyed by page and visual."""
    f = sales_lines(model)
    total = f["Sales"].sum()
    share = lambda col: f.groupby(col)["Sales"].sum().sort_values(ascending=False).to_frame("Sales").assign(  # noqa: E731
        share=lambda t: t["Sales"] / total)

    # ---------------------------------------------------------------- Overview
    kpi = pd.Series({"Total Sales": total, "Total Profit": f["Profit"].sum(),
                     "Profit Margin %": f["Profit"].sum() / total, "Total Orders": f["Order ID"].nunique()})
    yq = _kpis(f.groupby("YearQuarter"))
    overview = {
        "KPI cards": kpi.to_frame("value"),
        "Revenue and profit by year-quarter": yq,
        "Revenue by segment": share("Segment"),
        "Revenue by category": share("Category"),
        "Revenue by country (top 10)": share("Country").head(10),
        "Revenue by product line": share("ProductLines"),
    }

    # ---------------------------------------------------------------- Product
    daily = f.groupby(["ProductLines", "OrderDate"])["Sales"].sum().groupby("ProductLines").mean()
    sub = _kpis(f.groupby(["Category", "ProductLines"]))
    sub["ASPTD"] = daily.reindex(sub.index.get_level_values(1)).to_numpy()
    cat = _kpis(f.groupby("Category"))
    cat["ASPTD"] = f.groupby(["Category", "OrderDate"])["Sales"].sum().groupby("Category").mean()
    prod = _kpis(f.groupby(["Category", "ProductLines", "Product Name"]))
    cat_sales = f.groupby("Category")["Sales"].sum()
    prod["% Product Sales of Category Total"] = prod["Sales"] / cat_sales.reindex(
        prod.index.get_level_values(0)).to_numpy()
    prod["Product Sales Rank"] = prod["Sales"].rank(ascending=False, method="dense").astype(int)
    line_profit = f.groupby("ProductLines")["Profit"].sum().sort_values(ascending=False)
    product = {
        "Category matrix": cat,
        "Sub-category matrix": sub,
        "Product matrix (top 20 by sales)": prod.sort_values("Sales", ascending=False).head(20),
        "Profit by product line - top performers": line_profit.head(6).to_frame("Profit"),
        "Profit by product line - bottom performers": line_profit.tail(5).to_frame("Profit"),
        "Profit treemap by product line": line_profit.to_frame("Profit").assign(
            profit_share=lambda t: t["Profit"] / t["Profit"].sum(),
            margin=f.groupby("ProductLines")["Profit"].sum() / f.groupby("ProductLines")["Sales"].sum()),
        "Revenue by colour": f.groupby("Color")["Sales"].sum().sort_values(ascending=False).to_frame("Sales"),
        "Revenue by brand": f.groupby("Brand")["Sales"].sum().sort_values(ascending=False).to_frame("Sales"),
    }

    # ---------------------------------------------------------------- Customer
    cust = f.groupby(["Customer ID", "Customer Name", "Segment"]).agg(
        **{"Total Sales": ("Sales", "sum"), "Total Profit": ("Profit", "sum"), "Orders Count": ("Order ID", "nunique"),
           "LastPurchaseDate": ("OrderDate", "max")})
    cust["Profit Margin %"] = cust["Total Profit"] / cust["Total Sales"]
    cust["Customer Profit Rank"] = cust["Total Profit"].rank(ascending=False, method="dense").astype(int)
    aov = cust["Total Sales"] / cust["Orders Count"]
    hist, edges = np.histogram(aov.clip(upper=aov.quantile(0.99)), bins=20)
    customer = {
        "Sales and profit by segment": _kpis(f.groupby("Segment")),
        "Top 10 customers by profit": cust.sort_values("Total Profit", ascending=False).head(10),
        "Customers by average order value (histogram)": pd.DataFrame(
            {"bin_from": edges[:-1], "bin_to": edges[1:], "customers": hist}),
        "Purchase frequency by segment": cust.groupby("Segment")["Orders Count"].mean().to_frame(
            "avg orders per Customer ID"),
    }

    # ---------------------------------------------------------------- Geographic
    country = _kpis(f.groupby(["Country", "Market"]))
    geographic = {
        "Revenue and margin by country (map)": country.sort_values("Sales", ascending=False),
        "Revenue by market": share("Market"),
        "Profit by region": f.groupby("Region")["Profit"].sum().sort_values(ascending=False).to_frame("Profit"),
        "Country detail table (top 15)": country.sort_values("Sales", ascending=False).head(15),
    }

    # ---------------------------------------------------------------- Discount
    f["Discount level"] = (f["Discount"] * 100).round().astype(int)
    by_level = _kpis(f.groupby("Discount level"))
    discount = {
        "Revenue and discount amount by category": f.groupby("Category").agg(
            Revenue=("Sales", "sum"), **{"Discount Amount": ("DiscountAmount_ETL", "sum")}),
        "Revenue by discount level": by_level[["Sales"]],
        "Profit margin by discount level": by_level[["Profit Margin %"]],
        "Average discount by category and segment (heatmap)": f.pivot_table(
            index="Category", columns="Segment", values="Discount", aggfunc="mean"),
    }

    # ---------------------------------------------------------------- Operations
    orders = f.drop_duplicates("Order ID")
    ops_q = f.groupby("YearQuarter").agg(**{"Total Orders": ("Order ID", "nunique"), "Revenue": ("Sales", "sum")})
    ops_q["Average Sales per Order"] = ops_q["Revenue"] / ops_q["Total Orders"]
    ship = f.groupby("Ship Mode").agg(**{"Orders Count": ("Order ID", "nunique"),
                                         "Average Shipping Duration": ("ShippingDurationDays", "mean"),
                                         "Late Shipment Rate %": ("IsLateShipment", "mean"),
                                         "Total Shipping Cost": ("Shipping Cost", "sum"),
                                         "Revenue": ("Sales", "sum")})
    ship["Shipping Cost % of Revenue"] = ship["Total Shipping Cost"] / ship["Revenue"]
    operations = {
        "Orders and average sales per order by year-quarter": ops_q,
        "Orders by day of week": orders["OrderDate"].dt.day_name().value_counts(normalize=True).to_frame("share"),
        "Shipping detail by ship mode": ship.sort_values("Orders Count", ascending=False),
    }
    return {"Overview": overview, "Product": product, "Customer": customer, "Geographic": geographic,
            "Discount": discount, "Operations": operations}


def margin_drivers(lines: pd.DataFrame, period: str = "YearQuarter", item: str = "ProductLines") -> pd.DataFrame:
    """Split each period's margin gap to the all-period margin into a mix and a rate effect.

    mix  = sum_i (w_i,period - w_i,all) * m_i,all   (selling more of high- or low-margin lines)
    rate = sum_i w_i,period * (m_i,period - m_i,all) (earning more or less within each line)
    The two add up exactly to the gap. Also returns the effective discount
    (discount amount / pre-discount sales) for each period.
    """
    base = lines.groupby(item)[["Sales", "Profit"]].sum()
    base_w = base["Sales"] / base["Sales"].sum()
    base_m = base["Profit"] / base["Sales"]
    rows = []
    for key, part in lines.groupby(period):
        g = part.groupby(item)[["Sales", "Profit"]].sum().reindex(base.index, fill_value=0.0)
        w = g["Sales"] / g["Sales"].sum()
        m = (g["Profit"] / g["Sales"].replace(0, np.nan)).fillna(base_m)
        mix = float(((w - base_w) * base_m).sum())
        rate = float((w * (m - base_m)).sum())
        rows.append({period: key, "margin": part["Profit"].sum() / part["Sales"].sum(),
                     "revenue": part["Sales"].sum(), "mix_effect": mix, "rate_effect": rate,
                     "effective_discount": part["DiscountAmount_ETL"].sum() / part["OriginalSales"].sum()})
    out = pd.DataFrame(rows).set_index(period)
    out["gap_to_overall"] = out["mix_effect"] + out["rate_effect"]
    return out
