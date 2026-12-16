"""Exercise the exact functions embedded in the uploadable notebook."""
import json
from pathlib import Path
import unittest

import pandas as pd

path = Path(__file__).resolve().parents[1] / "notebooks/00_complete_analysis.ipynb"
cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
scope = {}
for cell in cells:
    if "functions" in cell["metadata"].get("tags", []):
        exec("".join(cell["source"]), scope)


class RetailTest(unittest.TestCase):
    def setUp(self):
        self.lines = pd.DataFrame({
            "Row ID": [1, 2, 3, 4, 5],
            "Customer ID": ["A", "A", "A", "B", "C"],
            "Order ID": ["A1", "A1", "A2", "B1", "C1"],
            "Order Date": ["2020-01-29", "2020-01-29", "2020-03-01", "2020-01-20", "2020-03-01"],
            "Sales": [20, 80, 25, 100, 0],
            "Profit": [10, -5, 3, 15, 0],
            "Discount": [0, 0.2, 0.3, 0, 0.5],
            "Sub-Category": ["Chairs"] * 5,
            "Market": ["US"] * 5
        })

    def test_normalize_and_quarantine(self):
        self.lines["Sales"] = ["$20.00", "80", "25", "100", "9999999999"]
        self.lines["Discount"] = ["0%", "20%", "0.3", "0", "50%"]
        self.lines.loc[0, "Customer ID"] = " a "
        rows = pd.concat([self.lines, self.lines.iloc[[0]]], ignore_index=True)
        valid, audit = scope["clean"](rows)
        self.assertEqual(list(audit.iloc[0, :4]), [6, 1, 1, 4])
        self.assertEqual(valid.customer_id.nunique(), 2)
        self.assertAlmostEqual(valid.discount.sum(), .5)

    def test_conflict_excludes_both_versions(self):
        self.lines.loc[0, "Row ID"] = 2
        valid, audit = scope["clean"](self.lines)
        self.assertNotIn(2, valid.row_id.to_list())
        self.assertEqual(audit.quarantined.item(), 3)

    def test_calendar_gap_and_weighted_margin(self):
        valid, _ = scope["clean"](self.lines)
        monthly = scope["monthly_kpis"](valid)
        self.assertEqual(monthly.orders.to_list(), [2, 1])
        self.assertAlmostEqual(monthly.margin.iloc[0], .10)
        self.assertTrue(pd.isna(monthly.mom.iloc[1]))

    def test_frequency_and_future_mask(self):
        self.lines.loc[4, "Sales"] = 10
        valid, _ = scope["clean"](self.lines)
        rfm, _, size, rates = scope["customer_views"](valid)
        self.assertEqual(rfm.loc["A", "frequency"], 2)
        self.assertEqual(rfm.loc["A", "monetary"], 125)
        self.assertEqual(size.sum(), 3)
        self.assertEqual(rates.iloc[0].to_list(), [1, 0, .5])
        self.assertTrue(pd.isna(rates.iloc[1, 1]))

    def full_data(self):
        raw = self.lines.copy()
        raw["Customer ID"] = ["A", "A", "A", "B", "C"]
        raw.loc[3, "Order ID"] = "A1"
        raw["Product ID"] = "FUR-1"
        raw["Segment"] = "Consumer"
        raw["Category"] = "Furniture"
        raw["Country"] = "USA"
        raw["Region"] = "East"
        raw["Ship Mode"] = "Standard Class"
        raw["Shipping Cost"] = "$1.25"
        raw["Quantity"] = ["2 value", "1", "109999", "-1", "3"]
        raw["Ship Date"] = ["2020-01-30", "2020-01-28", "2020-04-05", "2020-01-24", "2020-03-02"]
        return raw

    def test_order_bridge_and_dimension_grain(self):
        raw = self.full_data()
        lines, _ = scope["clean"](raw)
        _, fact, dims = scope["star_model"](raw, lines)
        report = scope["reconcile"](fact)
        self.assertEqual(report.unique_order_codes.item(), 2)
        self.assertEqual(report.account_orders.item(), 3)
        self.assertEqual(report.sales.item(), 225)
        self.assertAlmostEqual(report.aov.item(), 75)
        self.assertEqual(len(dims), 5)
        self.assertEqual(len(dims["DimCustomer"]), 2)
        self.assertEqual(len(dims["DimDate"]), 77)
        self.assertEqual(len(fact), 4)
        self.assertNotIn("customer_id", dims["DimCustomer"])

    def test_invalid_shipping_and_quantity_preserve_revenue(self):
        raw = self.full_data()
        lines, _ = scope["clean"](raw)
        _, fact, _ = scope["star_model"](raw, lines)
        self.assertEqual(fact.quantity.dropna().to_list(), [2, 1])
        self.assertEqual(fact.dispatch_days.dropna().to_list(), [1, 4])
        self.assertAlmostEqual(fact.shipping_cost.sum(), 5)
        self.assertEqual(fact.sales.sum(), lines.sales.sum())
