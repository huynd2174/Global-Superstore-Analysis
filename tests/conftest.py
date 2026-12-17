import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

EXCEL_EPOCH = pd.Timestamp("1899-12-30")
SUBCATS = [("Technology", "Phones"), ("Furniture", "Tables"), ("Office Supplies", "Paper"), ("Office Supplies", "Art")]
MARKETS = [("USCA", "Eastern US", "United States", "CA"), ("Europe", "Western Europe", "France", "ES"),
           ("Asia Pacific", "Oceania", "Australia", "ID")]


def make_raw(n_orders: int = 400, seed: int = 0) -> pd.DataFrame:
    """Synthetic raw extract with the same columns and ID conventions as the real file."""
    rng = np.random.default_rng(seed)
    rows, row_id = [], 1
    customers = [f"{a}{b}-{10000 + i}" for i, (a, b) in enumerate(zip("ABCDEFGHIJKLMNOPQRST", "UVWXYZABCDEFGHIJKLMN"))]
    for _ in range(n_orders):
        date = pd.Timestamp("2012-01-01") + pd.Timedelta(days=int(rng.integers(0, 1461)))
        market, region, country, prefix = MARKETS[rng.integers(len(MARKETS))]
        cust = customers[rng.integers(len(customers))]
        code = cust.replace("-", "") + "140"
        serial = (date - EXCEL_EPOCH).days
        order_id = f"{prefix}-{date.year}-{code}-{serial}"
        mode = ["Standard Class", "Second Class", "First Class", "Same Day"][rng.integers(4)]
        lag = {"Standard Class": 4, "Second Class": 2, "First Class": 1, "Same Day": 0}[mode]
        for _ in range(int(rng.integers(1, 4))):
            cat, sub = SUBCATS[rng.integers(len(SUBCATS))]
            qty = int(rng.integers(1, 6))
            disc = float(rng.choice([0, 0, 0.1, 0.2, 0.4]))
            price = float(rng.uniform(10, 300))
            sales = round(price * qty * (1 - disc), 2)
            profit = round(sales * (0.25 - 1.2 * disc), 2)
            rows.append({
                "Row ID": row_id, "Order ID": order_id, "Order Date": date, "Ship Date": date + pd.Timedelta(days=lag),
                "Ship Mode": mode, "Customer ID": cust + "1404", "Customer Name": f"Customer {cust}",
                "Segment": ["Consumer", "Corporate", "Home Office"][hash(cust) % 3], "Postal Code": np.nan,
                "City": "Paris", "State": "Ile-de-France", "Country": country, "Region": region, "Market": market,
                "Product ID": f"{sub[:3].upper()}-{int(rng.integers(1, 6))}", "Category": cat, "Sub-Category": sub,
                "Product Name": f"{sub} item", "Sales": sales, "Quantity": qty, "Discount": disc, "Profit": profit,
                "Shipping Cost": round(sales * 0.1, 2), "Order Priority": "Medium",
            })
            row_id += 1
    df = pd.DataFrame(rows)
    # product names must be consistent per product id
    df["Product Name"] = df["Product ID"] + " item"
    return df


@pytest.fixture
def raw_small():
    return make_raw()


@pytest.fixture
def clean_small(raw_small):
    from superstore import cleaning, features
    df, _ = cleaning.clean(raw_small)
    return features.add_features(cleaning.add_customer_key(df))
