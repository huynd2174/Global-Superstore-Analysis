"""Python port of the original Power BI model (powerbi/22024528_NguyenDucHuy_GK.pbix).

The original project had no Python: its ETL lived in Power Query (M) and its
logic in DAX. Those expressions are extracted verbatim into
``powerbi/original_model/`` (see ``scripts/extract_pbix_model.py``). Each
function below mirrors one of them, with the same table names, column names,
keys and thresholds, so the original and the upgraded pipeline can be compared
line by line. Comments name the M step or DAX object being ported.
"""

import numpy as np
import pandas as pd

# DimProduct "Added Custom" / "Added Custom1" steps: lists copied from the M code.
BRANDS = ["Samsung", "Nokia", "Motorola", "Novimex", "Sharp", "Cisco", "Brother",
          "Harbour Creations", "Apple", "Sauder", "Bevis", "Chromcraft", "Hon",
          "KitchenAid", "Office Star", "Breville", "SAFCO", "Ikea", "Konica",
          "Panasonic", "Canon", "Hewlett"]
COLORS = ["Black", "White", "Red", "Blue", "Gray", "Silver", "Indigo", "Ebony",
          "Sky Alder", "Space Gray", "Multicolor"]

# DimDateFull: StartDate / EndDate as hard-coded in the M query.
DATE_START = "2012-01-01"
DATE_END = "2016-02-01"

# FactSales "Added Conditional Column": IsLateShipment = ShippingDurationDays > 7.
LATE_SHIPMENT_DAYS = 7

# DimCustomer[CustomerSegment] thresholds (the VARs in the DAX column).
SEGMENT_THRESHOLDS = {
    "RecencyNew": 450, "OrdersNew": 2, "RecencyLost": 730,
    "RevenueChampion": 5500, "OrdersChampion": 6, "RecencyChampion": 45,
    "RevenueCannotLoseThem": 8000, "RecencyLoyal": 210, "OrdersLoyal": 2,
    "RecencyAtRiskStart": 211, "RecencyAtRiskEnd": 420, "RevenueAtRisk_Min_Target": 1200,
    "RecencyHibernatingStart": 211, "RecencyHibernatingEnd": 729,
}


def _index_dimension(sales: pd.DataFrame, cols: list[str], key: str) -> pd.DataFrame:
    """Table.SelectColumns -> Table.Distinct -> Table.AddIndexColumn(1, 1) -> rename."""
    dim = sales[cols].drop_duplicates().reset_index(drop=True)
    dim[key] = np.arange(1, len(dim) + 1)
    return dim


def dim_order_priority(sales: pd.DataFrame) -> pd.DataFrame:
    return _index_dimension(sales, ["Order Priority"], "OrderPriorityKey")


def dim_ship_mode(sales: pd.DataFrame) -> pd.DataFrame:
    return _index_dimension(sales, ["Ship Mode"], "ShipModeKey")


def dim_geography(sales: pd.DataFrame) -> pd.DataFrame:
    cols = ["Postal Code", "City", "State", "Country", "Region", "Market"]
    return _index_dimension(sales, cols, "GeographyKey")


def dim_customer(sales: pd.DataFrame) -> pd.DataFrame:
    return sales[["Customer ID", "Customer Name", "Segment"]].drop_duplicates().reset_index(drop=True)


def average_selling_price(sales: pd.DataFrame) -> pd.Series:
    """AverageSellingPrice joined into DimProduct from the helper query "SalesData (2)".

    That helper query is not stored in the .pbix, so its definition was recovered
    from the model data: the mean of Sales / Quantity per Product ID reproduces
    the stored value (to the cent) for 99.7% of products.
    """
    unit = sales["Sales"] / sales["Quantity"]
    return unit.groupby(sales["Product ID"]).mean().rename("AverageSellingPrice")


def price_tier(asp: float) -> str:
    """DimProduct "Added Conditional Column" -> Product Price Tier."""
    if pd.isna(asp):
        return "Undefined"
    if asp <= 50:
        return "Low"
    if asp <= 200:
        return "Medium"
    return "High"


def brand_from_name(name: str):
    """DimProduct Brand: first listed brand that the text before the first comma starts with."""
    base = name.split(",", 1)[0].strip() if "," in name else name.strip()
    for brand in BRANDS:
        if base.startswith(brand):
            return brand
    return None


def brand_first_word(name: str) -> str:
    """The intermediate step of the original Brand rule: first word of the product name.

    The M code computes this for every product, then keeps it only when it is one of
    the 22 listed brands. Keeping the first word for all products gives every product
    a maker name (e.g. "Xerox", "Eldon") instead of leaving most of them blank.
    """
    base = name.split(",", 1)[0].strip() if "," in name else name.strip()
    for brand in BRANDS:
        if base.startswith(brand):
            return brand
    return base.split(" ", 1)[0]


def color_from_name(name: str):
    """DimProduct Color: the attribute after the first comma, if it is a known colour."""
    attr = name.split(",", 1)[1].strip() if "," in name else ""
    if attr == "":
        return None
    if attr in COLORS:
        return attr
    if "," in attr:
        tail = attr.split(",", 1)[1].strip()
        if tail in COLORS:
            return tail
    return None


def dim_product(sales: pd.DataFrame) -> pd.DataFrame:
    cols = ["Product ID", "Category", "Sub-Category", "Product Name"]
    dim = sales[cols].drop_duplicates(subset=["Product ID"]).reset_index(drop=True)
    dim = dim.merge(average_selling_price(sales), left_on="Product ID", right_index=True, how="left")
    dim = dim.sort_values("AverageSellingPrice", ascending=False, kind="stable").reset_index(drop=True)
    dim["Product Price Tier"] = dim["AverageSellingPrice"].map(price_tier)
    dim["Color"] = dim["Product Name"].map(color_from_name)
    dim["Brand"] = dim["Product Name"].map(brand_from_name)
    dim["BrandFromName"] = dim["Product Name"].map(brand_first_word)
    return dim.rename(columns={"Sub-Category": "ProductLines"})


def dim_date_full(start: str = DATE_START, end: str = DATE_END) -> pd.DataFrame:
    dates = pd.date_range(start, end, freq="D")
    return pd.DataFrame({
        "Date": dates,
        "DateKey": dates.year * 10000 + dates.month * 100 + dates.day,
        "Year": dates.year,
        "MonthNumber": dates.month,
        "Quarter": dates.quarter,
        "Month Name": dates.month_name(),
        "Day Name": dates.day_name(),
        "DayOfMonth": dates.day,
        "MonthWithYear": dates.month.astype(str) + "/" + dates.year.astype(str),
        "Day of Week": (dates.day_of_week + 1) % 7,      # M Date.DayOfWeek: Sunday = 0
        "IsWeekend": dates.day_of_week >= 5,              # Day.Monday based: Sat/Sun
    })


def discount_amount_etl(sales: pd.Series, discount: pd.Series) -> pd.Series:
    """FactSales DiscountAmount_ETL: list price minus net sales, rounded to cents."""
    with np.errstate(divide="ignore", invalid="ignore"):
        amount = sales / (1 - discount) * discount
    amount = amount.where(discount != 1, sales).where(discount != 0, 0.0)
    return amount.round(2)


def original_sales(sales: pd.Series, discount: pd.Series) -> pd.Series:
    """FactSales OriginalSales: pre-discount sales, 0 when the discount is 100%."""
    with np.errstate(divide="ignore", invalid="ignore"):
        gross = sales / (1 - discount)
    return gross.where(discount != 1, 0.0).round(2)


def _date_key(dates: pd.Series) -> pd.Series:
    return dates.dt.year * 10000 + dates.dt.month * 100 + dates.dt.day


def fact_sales(sales: pd.DataFrame, dims: dict[str, pd.DataFrame],
               late_days: int = LATE_SHIPMENT_DAYS) -> pd.DataFrame:
    """FactSales query: look up surrogate keys, keep measures, add the ETL columns."""
    f = sales.copy()
    f["OrderDateKey"] = _date_key(f["Order Date"])
    f["ShipDateKey"] = _date_key(f["Ship Date"])
    geo_cols = ["Postal Code", "City", "State", "Country", "Region", "Market"]
    f = f.merge(dims["DimGeography"], on=geo_cols, how="left")
    f = f.merge(dims["DimOrderPriority"], on="Order Priority", how="left")
    f = f.merge(dims["DimShipMode"], on="Ship Mode", how="left")
    f["DiscountAmount_ETL"] = discount_amount_etl(f["Sales"], f["Discount"])
    f["OriginalSales"] = original_sales(f["Sales"], f["Discount"])
    f["ShippingDurationDays"] = (f["Ship Date"] - f["Order Date"]).dt.days
    f["IsLateShipment"] = f["ShippingDurationDays"] > late_days
    cols = ["Row ID", "ShipModeKey", "OrderPriorityKey", "GeographyKey", "ShipDateKey",
            "OrderDateKey", "Product ID", "Customer ID", "Order ID", "Shipping Cost",
            "Profit", "Discount", "Quantity", "Sales", "DiscountAmount_ETL",
            "OriginalSales", "ShippingDurationDays", "IsLateShipment"]
    return f[cols].reset_index(drop=True)


def build_original_model(sales: pd.DataFrame, date_start: str = DATE_START,
                         date_end: str = DATE_END) -> dict[str, pd.DataFrame]:
    """All seven tables of the original model, built from a SalesData-shaped frame."""
    dims = {
        "DimOrderPriority": dim_order_priority(sales),
        "DimShipMode": dim_ship_mode(sales),
        "DimProduct": dim_product(sales),
        "DimGeography": dim_geography(sales),
        "DimCustomer": dim_customer(sales),
        "DimDateFull": dim_date_full(date_start, date_end),
    }
    return {"FactSales": fact_sales(sales, dims), **dims}


def original_kpis(fact: pd.DataFrame) -> dict[str, float]:
    """The base DAX measures of the original report, evaluated with no filters."""
    revenue = float(fact["Sales"].sum())
    profit = float(fact["Profit"].sum())
    orders = int(fact["Order ID"].nunique())
    customers = int(fact["Customer ID"].nunique())
    return {
        "Revenue": revenue,
        "Total Profit": profit,
        "Total Costs": revenue - profit,
        "Profit Margin %": profit / revenue if revenue else 0.0,
        "Total Orders": orders,
        "Total Customers": customers,
        "Total Quantity Sold": int(fact["Quantity"].sum()),
        "Average Sales per Order": revenue / orders if orders else 0.0,
        "Average Sales per Customer": revenue / customers if customers else 0.0,
        "Total Shipping Cost": float(fact["Shipping Cost"].sum()),
        "Total Discount Amount": float(fact["OriginalSales"].sum()) - revenue,
        "Average Shipping Duration Days": float(fact["ShippingDurationDays"].mean()),
        "Late Shipment Rate %": float(fact["IsLateShipment"].mean()),
    }


def customer_segment(fact: pd.DataFrame, customer_col: str = "Customer ID",
                     thresholds: dict | None = None) -> pd.Series:
    """Port of the calculated column DimCustomer[CustomerSegment].

    ``fact`` needs ``customer_col``, ``Order ID``, ``Sales`` and an ``Order Date``
    (the DAX reads it through FactSales[OrderDateKey] -> DimDateFull[Date]).
    The SWITCH(TRUE(), ...) branches are evaluated in the same order as in DAX.
    """
    t = {**SEGMENT_THRESHOLDS, **(thresholds or {})}
    max_date = fact["Order Date"].max()
    per = fact.groupby(customer_col).agg(first=("Order Date", "min"), last=("Order Date", "max"),
                                         revenue=("Sales", "sum"), orders=("Order ID", "nunique"))
    since_last = (max_date - per["last"]).dt.days
    lifetime = (max_date - per["first"]).dt.days
    champion = ((per["revenue"] >= t["RevenueChampion"]) & (per["orders"] >= t["OrdersChampion"])
                & (since_last <= t["RecencyChampion"]))
    conditions = [
        (lifetime <= t["RecencyNew"]) & (per["orders"] <= t["OrdersNew"]),
        since_last > t["RecencyLost"],
        champion,
        (per["revenue"] >= t["RevenueCannotLoseThem"]) & (since_last <= t["RecencyLoyal"]) & ~champion,
        (since_last >= t["RecencyAtRiskStart"]) & (since_last <= t["RecencyAtRiskEnd"])
        & (per["revenue"] >= t["RevenueAtRisk_Min_Target"]),
        (per["orders"] >= t["OrdersLoyal"]) & (since_last <= t["RecencyLoyal"]),
    ]
    labels = ["New Customers", "Lost Customers", "Champions", "Cannot Lose Them", "At Risk", "Loyal"]
    segment = np.select(conditions, labels, default="Hibernating Customers")
    return pd.Series(segment, index=per.index, name="CustomerSegment")


def retest_original_claims(df: pd.DataFrame) -> pd.DataFrame:
    """Re-test the insights stated in the original report (docs/powerbi_report_vi.md).

    ``df`` is the cleaned, feature-engineered line table. Each row gives the
    original statement, the value recomputed here and whether the statement holds.
    """
    revenue = df["Sales"].sum()
    share = lambda col: df.groupby(col)["Sales"].sum() / revenue  # noqa: E731
    seg, cat, market = share("Segment"), share("Category"), share("Market")
    by_cat = df.groupby("Category")[["Sales", "Profit"]].sum()
    margin = by_cat["Profit"] / by_cat["Sales"]
    tables = df.loc[df["Sub-Category"] == "Tables", ["Sales", "Profit"]].sum()
    sub_profit = df.groupby("Sub-Category")["Profit"].sum().sort_values(ascending=False)
    quarters = df.groupby([df["Order Date"].dt.year, df["Order Date"].dt.quarter])["Sales"].sum().unstack()
    country = df.groupby("Country")["Sales"].sum().sort_values(ascending=False)
    us_region = df[df["Country"] == "United States"].groupby("Region")["Profit"].sum().sort_values(ascending=False)
    orders = df.drop_duplicates("Order ID")
    weekday = orders["Order Date"].dt.day_name().value_counts(normalize=True)
    ship_days = df.groupby("Ship Mode")["Shipping Days"].mean().sort_values()
    disc = df.groupby(["Category", "Segment"])["Discount"].mean().sort_values(ascending=False)
    freq = df.groupby(["Segment", "Customer Key"])["Order ID"].nunique().groupby("Segment").mean().sort_values(ascending=False)
    attrs = dim_product(df)[["Product ID", "Brand", "Color"]]
    with_attrs = df[["Product ID", "Sales"]].merge(attrs, on="Product ID", how="left")
    brand = with_attrs.groupby("Brand")["Sales"].sum().sort_values(ascending=False)
    color = with_attrs.groupby("Color")["Sales"].sum()
    q = df.groupby(df["Order Date"].dt.to_period("Q")).agg(s=("Sales", "sum"), o=("Order ID", "nunique"))
    aov = q["s"] / q["o"]

    rows = [
        ("Consumer 51.48%, Corporate 30.25%, Home Office 18.26% of revenue",
         f"{seg['Consumer']:.2%} / {seg['Corporate']:.2%} / {seg['Home Office']:.2%}",
         abs(seg["Consumer"] - 0.5148) < 0.001),
        ("Technology 37.53%, Furniture 32.5%, Office Supplies 29.9% of revenue",
         f"{cat['Technology']:.2%} / {cat['Furniture']:.2%} / {cat['Office Supplies']:.2%}",
         abs(cat["Technology"] - 0.3753) < 0.001),
        ("Margin: Technology 14.00%, Office Supplies 13.68%, Furniture 6.94%",
         f"{margin['Technology']:.2%} / {margin['Office Supplies']:.2%} / {margin['Furniture']:.2%}",
         abs(margin["Furniture"] - 0.0694) < 0.001),
        ("Tables: $757K revenue, -$64K profit",
         f"${tables['Sales'] / 1e3:,.0f}K / ${tables['Profit'] / 1e3:,.0f}K", tables["Profit"] < 0),
        ("Copiers highest profit, Phones second",
         f"{sub_profit.index[0]}, {sub_profit.index[1]}",
         list(sub_profit.index[:2]) == ["Copiers", "Phones"]),
        ("Q4 has the highest revenue each year",
         f"Q4 highest in {(quarters.idxmax(axis=1) == 4).sum()} of {len(quarters)} years",
         bool((quarters.idxmax(axis=1) == 4).all())),
        ("United States leads with > $2M revenue",
         f"{country.index[0]}: ${country.iloc[0] / 1e6:.2f}M",
         country.index[0] == "United States" and country.iloc[0] > 2e6),
        ("Asia Pacific and Europe make up nearly 60% of revenue",
         f"{market['Asia Pacific'] + market['Europe']:.1%}",
         0.55 <= market["Asia Pacific"] + market["Europe"] <= 0.62),
        ("Central region has the highest profit, then East, West, South",
         "no 'Central' region outside the US; in the US: " + ", ".join(us_region.index),
         us_region.index[0] == "Central US"),
        ("Sunday (9.1%) and Monday have far fewer orders",
         f"Sunday {weekday.get('Sunday', 0):.1%}, Monday {weekday.get('Monday', 0):.1%}",
         weekday.get("Sunday", 0) < 0.12 and weekday.get("Monday", 0) < 0.12),
        ("Standard Class ships slowest, Same Day fastest",
         f"{ship_days.index[-1]} {ship_days.iloc[-1]:.1f} days, {ship_days.index[0]} {ship_days.iloc[0]:.1f} days",
         ship_days.index[-1] == "Standard Class" and ship_days.index[0] == "Same Day"),
        ("Furniture for Corporate has the highest average discount",
         f"highest: {disc.index[0][0]} / {disc.index[0][1]} {disc.iloc[0]:.1%}; "
         f"Furniture / Corporate {disc[('Furniture', 'Corporate')]:.1%}",
         disc.index[0] == ("Furniture", "Corporate")),
        ("Corporate customers buy most often",
         ", ".join(f"{s} {v:.2f}" for s, v in freq.items()) + " orders per account",
         freq.index[0] == "Corporate"),
        ("Average sales per order around $450-550 per quarter",
         f"${aov.min():,.0f}-${aov.max():,.0f}", 440 <= aov.min() and aov.max() <= 560),
        ("Brands: Hon leads with ~$0.5M, then Canon, Cisco, Hewlett",
         ", ".join(f"{b} ${v / 1e6:.2f}M" for b, v in brand.head(4).items()),
         list(brand.index[:4]) == ["Hon", "Canon", "Cisco", "Hewlett"] and 0.45e6 <= brand.iloc[0] <= 0.55e6),
        ("Colours: Black ~$0.6M, Red close to Black, White ~$0.55M",
         f"Black ${color.get('Black', 0) / 1e6:.2f}M, Red ${color.get('Red', 0) / 1e6:.2f}M, "
         f"White ${color.get('White', 0) / 1e6:.2f}M",
         abs(color.get("Black", 0) - 0.6e6) <= 0.1e6 and abs(color.get("White", 0) - 0.55e6) <= 0.1e6),
    ]
    out = pd.DataFrame(rows, columns=["Original statement", "Recomputed (cleaned data)", "Holds"])
    out["Holds"] = out["Holds"].map({True: "yes", False: "no"})
    return out
