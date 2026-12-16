"""Extract the original Power BI model's code and check the Python port against it.

The original project (powerbi/22024528_NguyenDucHuy_GK.pbix) keeps its ETL in
Power Query (M) and its logic in DAX. This script:

1. writes every M query, DAX measure, calculated column and relationship to
   powerbi/original_model/ so the original logic is readable and versioned;
2. checks src/superstore/original_model.py against the data stored in the model
   (brand, colour, price tier, discount columns, CustomerSegment, calendar)
   -> reports/metrics/original_model_parity.json;
3. reconciles the original model with the upgraded cleaning pipeline
   -> reports/metrics/original_vs_upgraded.json.

Needs the optional dependency ``pbixray`` (pip install pbixray); it is not
used by the notebook or the tests.

    python scripts/extract_pbix_model.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from superstore import original_model as om  # noqa: E402
from superstore.cleaning import add_customer_key, clean, load_raw  # noqa: E402

PBIX = ROOT / "powerbi" / "22024528_NguyenDucHuy_GK.pbix"
OUT = ROOT / "powerbi" / "original_model"
METRICS = ROOT / "reports" / "metrics"
AUTO_TABLES = ("DateTableTemplate", "LocalDateTable")


def dump_code(model) -> dict:
    (OUT / "power_query").mkdir(parents=True, exist_ok=True)
    for _, row in model.power_query.iterrows():
        (OUT / "power_query" / f"{row.TableName}.pq").write_text(row.Expression.strip() + "\n", encoding="utf-8")

    measures = model.dax_measures
    measures = measures[measures["Expression"].notna()]
    blocks = [f"-- {r.TableName}[{r.Name}]\n{r.Name} =\n{str(r.Expression).strip()}\n" for _, r in measures.iterrows()]
    (OUT / "measures.dax").write_text("\n".join(blocks), encoding="utf-8")

    cols = model.dax_columns
    cols = cols[~cols["TableName"].str.startswith(AUTO_TABLES)]
    blocks = [f"-- {r.TableName}[{r.ColumnName}] (calculated column)\n{r.ColumnName} =\n{str(r.Expression).strip()}\n"
              for _, r in cols.iterrows()]
    (OUT / "calculated_columns.dax").write_text("\n".join(blocks), encoding="utf-8")

    rel = model.relationships
    rel = rel[~rel["ToTableName"].str.startswith(AUTO_TABLES)]
    rel[["FromTableName", "FromColumnName", "ToTableName", "ToColumnName", "IsActive",
         "Cardinality", "CrossFilteringBehavior"]].to_csv(OUT / "relationships.csv", index=False)

    schema = model.schema
    schema = schema[~schema["TableName"].str.startswith(AUTO_TABLES)]
    schema.to_csv(OUT / "schema.csv", index=False)
    return {"power_query": int(len(model.power_query)), "measures": int(len(measures)),
            "calculated_columns": int(len(cols)), "relationships": int(len(rel))}


def parity(tables: dict) -> dict:
    f = tables["FactSales"].copy()
    for col in ("Sales", "Discount", "Profit"):
        f[col] = f[col].astype(float)
    p, c, d = tables["DimProduct"], tables["DimCustomer"], tables["DimDateFull"]

    def share(a, b) -> float:
        return float((pd.Series(a).fillna("<null>").to_numpy() == pd.Series(b).fillna("<null>").to_numpy()).mean())

    f["Order Date"] = pd.to_datetime(f["OrderDateKey"].astype(str))
    segment = om.customer_segment(f).reindex(c["Customer ID"])
    port_dates = om.dim_date_full().set_index("Date")
    model_dates = d.set_index("Date").reindex(port_dates.index)
    return {
        "DimProduct.Brand": share(p["Product Name"].map(om.brand_from_name), p["Brand"]),
        "DimProduct.Color": share(p["Product Name"].map(om.color_from_name), p["Color"]),
        "DimProduct.Product Price Tier": share(p["AverageSellingPrice"].astype(float).map(om.price_tier),
                                               p["Product Price Tier"]),
        "FactSales.DiscountAmount_ETL": float(np.isclose(om.discount_amount_etl(f["Sales"], f["Discount"]),
                                                         f["DiscountAmount_ETL"].astype(float), atol=0.011).mean()),
        "FactSales.OriginalSales": float(np.isclose(om.original_sales(f["Sales"], f["Discount"]),
                                                    f["OriginalSales"].astype(float), atol=0.011).mean()),
        "DimCustomer.CustomerSegment": share(segment.to_numpy(), c["CustomerSegment"]),
        "DimDateFull.rows": [int(len(port_dates)), int(len(d))],
        "DimDateFull.Day of Week": share(port_dates["Day of Week"], model_dates["Day of Week"].astype(int)),
        "DimDateFull.IsWeekend": share(port_dates["IsWeekend"], model_dates["IsWeekend"]),
    }


def reconcile(tables: dict) -> dict:
    f = tables["FactSales"].copy()
    for col in ("Sales", "Profit"):
        f[col] = f[col].astype(float)
    f["Row ID"] = f["Row ID"].astype(int)
    raw = load_raw(ROOT / "data" / "raw" / "global_superstore_2016_with_errors.xlsx")
    df, _ = clean(raw)
    df = add_customer_key(df)
    model = om.build_original_model(df)
    kpi_orig = om.original_kpis(f)
    kpi_new = om.original_kpis(model["FactSales"])

    seg_orig = tables["DimCustomer"]["CustomerSegment"].value_counts()
    seg_new = om.customer_segment(df, "Customer ID").value_counts()
    seg_key = om.customer_segment(df, "Customer Key").value_counts()
    return {
        "raw_rows": int(len(raw)),
        "original": {"rows": int(len(f)), "kpis": kpi_orig,
                     "negative_shipping_durations": int((f["ShippingDurationDays"] < 0).sum()),
                     "max_shipping_duration_days": int(f["ShippingDurationDays"].max()),
                     "late_shipments": int(f["IsLateShipment"].sum())},
        "upgraded": {"rows": int(len(df)), "kpis": kpi_new,
                     "negative_shipping_durations": int((model["FactSales"]["ShippingDurationDays"] < 0).sum()),
                     "max_shipping_duration_days": int(model["FactSales"]["ShippingDurationDays"].max()),
                     "late_shipments": int(model["FactSales"]["IsLateShipment"].sum()),
                     "customer_keys": int(df["Customer Key"].nunique())},
        "rows_only_in_upgraded": int(len(set(df["Row ID"]) - set(f["Row ID"]))),
        "rows_only_in_original": int(len(set(f["Row ID"]) - set(df["Row ID"]))),
        "customer_segment_counts": {
            "original_model": {k: int(v) for k, v in seg_orig.items()},
            "same_rule_clean_data_customer_id": {k: int(v) for k, v in seg_new.items()},
            "same_rule_clean_data_customer_key": {k: int(v) for k, v in seg_key.items()},
        },
    }


def main() -> None:
    from pbixray import PBIXRay

    model = PBIXRay(str(PBIX))
    counts = dump_code(model)
    names = ["FactSales", "DimProduct", "DimCustomer", "DimGeography", "DimShipMode",
             "DimOrderPriority", "DimDateFull"]
    tables = {name: model.get_table(name) for name in names}
    METRICS.mkdir(parents=True, exist_ok=True)
    result = {"extracted": counts, "parity": parity(tables)}
    (METRICS / "original_model_parity.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (METRICS / "original_vs_upgraded.json").write_text(json.dumps(reconcile(tables), indent=2, default=float),
                                                       encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
