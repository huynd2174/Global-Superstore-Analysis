# Power BI Guide: the Original Model, What Changed, and How to Refresh It

The original report is `powerbi/22024528_NguyenDucHuy_GK.pbix` (8 pages: Overview ×3, Product, Shipment ×2, Customer ×2). Its code was extracted with `scripts/extract_pbix_model.py` into [`powerbi/original_model/`](../powerbi/original_model/):

| File | Content |
|---|---|
| `power_query/*.pq` | the 7 Power Query (M) queries: FactSales, DimCustomer, DimProduct, DimGeography, DimShipMode, DimOrderPriority, DimDateFull |
| `measures.dax` | the 46 DAX measures (Revenue, Total Profit, Profit Margin %, Sales SPLY, Sales YoY Growth %, Sales YTD, Late Shipment Rate %, Product Sales Rank, Customer Profit Rank, New/Retained Customers, ...) |
| `calculated_columns.dax` | `DimCustomer[CustomerSegment]`, the rule-based customer segmentation |
| `relationships.csv`, `schema.csv` | model relationships and every column with its type |

The base query `SalesData` (the Excel import and cleaning steps) and the helper `SalesData (2)` are not stored in the file, so they could not be extracted.

## 1. Original model, ported to Python

`src/superstore/original_model.py` reproduces each query and the CustomerSegment column with the same names, keys and thresholds. Checked against the data stored in the `.pbix` (`reports/metrics/original_model_parity.json`), it matches **100%** of rows for Brand, Color, Product Price Tier, DiscountAmount_ETL, OriginalSales, CustomerSegment and the calendar. `AverageSellingPrice` (from the missing helper query) was recovered as the mean of Sales / Quantity per product, which matches 99.7% of products.

```mermaid
erDiagram
    FactSales }o--|| DimCustomer : "Customer ID"
    FactSales }o--|| DimProduct : "Product ID"
    FactSales }o--|| DimGeography : GeographyKey
    FactSales }o--|| DimShipMode : ShipModeKey
    FactSales }o--|| DimOrderPriority : OrderPriorityKey
    FactSales }o--|| DimDateFull : "OrderDateKey (active)"
    FactSales }o..|| DimDateFull : "ShipDateKey (add as inactive)"
```

| Table | Grain | Rows (original .pbix) | Rows (rebuilt from cleaned data) | Key |
|---|---|---|---|---|
| FactSales | order line | 51,281 | 51,290 | Row ID |
| DimCustomer | Customer ID | 17,414 | 17,415 | Customer ID |
| DimProduct | Product ID | 3,788 | 3,788 | Product ID |
| DimGeography | postal code × city × state × country × region × market | 3,856 | 3,856 | GeographyKey |
| DimShipMode / DimOrderPriority | ship mode / priority | 4 / 4 | 4 / 4 | ShipModeKey / OrderPriorityKey |
| DimDateFull | day, 2012-01-01 to 2016-02-01 | 1,493 | 1,493 | DateKey |

## 2. What the upgrade found in the original model

| Original | Finding | Change |
|---|---|---|
| Dates loaded as typed | 128 lines had a negative `ShippingDurationDays` (down to -320) because of day/month swaps | cleaned dates: every shipment takes 0-7 days; `check_star_schema()` rejects negative durations |
| `IsLateShipment = ShippingDurationDays > 7`, `Late Shipment Rate %` = 0.21% | all 109 "late" lines were date errors; after cleaning the rate is 0% | measure kept for compatibility, but not reported as a KPI: the data has no promised delivery date |
| `Total Customers = DISTINCTCOUNT(FactSales[Customer ID])` = 17,414 | US Customer IDs carry a regional digit, so one person can have up to four IDs | `DimCustomer[Customer Key]` added; count people with `DISTINCTCOUNT(DimCustomer[Customer Key])` = 15,707 |
| `DimProduct[Brand]` keeps 22 listed brands, `Color` a fixed list | they cover 46% and 18% of revenue, so brand/colour visuals describe a minority of sales | `DimProduct[BrandFromName]` added: the original rule's intermediate step (first word of the name), 100% coverage |
| `CustomerSegment` with fixed thresholds | only 1 Champion and 10 "Cannot Lose Them" customers out of 17,414 | notebook 12.2 compares it with quintile-based RFM and K-Means; thresholds should come from the data |
| `FirstOrderDate` / `FirstOrderDateKey` are measures using `ALLEXCEPT(DimCustomer, ...)`, which leaves the date filter in place | under a year filter they return the first order *in that year*, so `New Customers Count` = all active customers (2015: 7,014 vs 4,206 really new) and `Retained Customers Count` = customers with no order in the year (BLANK < date is TRUE; 8,693 vs 2,808 returning). Totals without a date filter are correct (`sql/11`; derived from DAX filter-context rules, not executed in Power BI here) | use `New Customers (fixed)` and `Returning Customers` below |
| `Profit YOY Growth %` divides `Current Year Profit` (whole year, via `ALL(DimDateFull)` + `VALUES(Year)`) by `Profit SPLY` (same period last year) | correct on a yearly visual, wrong on a quarter or month visual (full-year profit vs one month) | use `DIVIDE([Total Profit] - [Profit SPLY], [Profit SPLY])`, like the original `Sales YoY Growth %` |
| ShipDateKey has no relationship | measures by ship date are impossible | add an inactive relationship and use `USERELATIONSHIP` |
| README KPI card "Total Orders 25,273" | the model itself gives 25,723 (probably a typo in the README) | original README kept as is in `docs/powerbi_report_vi.md`; numbers in this repo come from the model |

## 3. Refresh the report from the cleaned data

1. Run the notebook; `outputs/powerbi/` (or `/kaggle/working/outputs/powerbi/`) gets one CSV per original table, same names and columns, plus `DimCustomer[Customer Key]`.
2. In the `.pbix`, open Power Query and point each table's source at its CSV instead of `SalesData` (the original transformations are already applied in Python, so the queries become a plain CSV load).
3. All original measures keep working, because table and column names are unchanged. Mark `DimDateFull` as the date table.

## 4. Measures added on top of the original ones

```DAX
Total Customer Accounts = DISTINCTCOUNT ( DimCustomer[Customer Key] )

New Customers (fixed) =
    VAR PeriodStart = MIN ( DimDateFull[DateKey] )
    VAR PeriodEnd = MAX ( DimDateFull[DateKey] )
    RETURN
        COUNTROWS (
            FILTER (
                VALUES ( FactSales[Customer ID] ),
                VAR FirstKey = CALCULATE ( MIN ( FactSales[OrderDateKey] ), REMOVEFILTERS ( DimDateFull ) )
                RETURN FirstKey >= PeriodStart && FirstKey <= PeriodEnd
            )
        )

Returning Customers =
    VAR PeriodStart = MIN ( DimDateFull[DateKey] )
    RETURN
        COUNTROWS (
            FILTER (
                VALUES ( FactSales[Customer ID] ),
                CALCULATE ( MIN ( FactSales[OrderDateKey] ), REMOVEFILTERS ( DimDateFull ) ) < PeriodStart
            )
        )

Loss Amount = - CALCULATE ( [Total Profit], FactSales[Profit] < 0 )
Loss Line % = DIVIDE ( CALCULATE ( COUNTROWS ( FactSales ), FactSales[Profit] < 0 ), COUNTROWS ( FactSales ) )
High Discount Loss Share % =
    DIVIDE (
        - CALCULATE ( [Total Profit], FactSales[Profit] < 0, FactSales[Discount] > 0.3 ),
        [Loss Amount]
    )
Effective Discount % = DIVIDE ( [Total Discount Amount], [Total Original Sales] )
Shipping Cost % = DIVIDE ( [Total Shipping Cost], [Revenue] )
Sales 3M Avg =
    AVERAGEX ( DATESINPERIOD ( DimDateFull[Date], MAX ( DimDateFull[Date] ), -3, MONTH ), CALCULATE ( [Revenue] ) )
Orders by Ship Date =
    CALCULATE ( [Total Orders], USERELATIONSHIP ( FactSales[ShipDateKey], DimDateFull[DateKey] ) )
```

`Total Discount Amount`, `Total Original Sales`, `Revenue`, `Total Profit`, `Total Orders` and `Total Shipping Cost` are the original measures.

## 5. KPI definitions

| KPI | Definition (original measure) | Original .pbix | Cleaned data |
|---|---|---|---|
| Revenue | `Revenue` = Σ Sales | $12,640,484 | $12,642,502 |
| Profit | `Total Profit` | $1,467,178 | $1,467,529 |
| Profit margin | `Profit Margin %` | 11.61% | 11.61% |
| Orders | `Total Orders` = distinct Order ID | 25,723 | 25,728 |
| Customers | `Total Customers` (Customer ID) / added `Total Customer Accounts` | 17,414 | 17,415 / 15,707 |
| Avg shipping days | `Average Shipping Duration Days` | 3.95 (with date errors) | 3.97 |
| Late shipment rate | `Late Shipment Rate %` | 0.21% (date errors) | 0% |
| High-discount loss share | added | – | 88% |

## 6. Suggested page changes

* **Overview:** add `High Discount Loss Share %` next to the profit card.
* **Shipment:** replace the late-shipment visuals with shipping cost % by ship mode.
* **Customer:** import `outputs/tables/customer_rfm_scores.csv` (it carries the RFM segment, K-Means cluster and the original segment per `Customer Key`) and relate it to `DimCustomer[Customer Key]`.
