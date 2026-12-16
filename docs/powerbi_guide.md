# Power BI Guide: Star Schema, DAX Measures and KPI Definitions

The original report (`powerbi/22024528_NguyenDucHuy_GK.pbix`, 8 pages: Overview ×3, Product, Shipment ×2, Customer ×2) loads the raw workbook through Power Query. The notebook now produces a cleaned, validated star schema that can replace that source, so the dashboard and the Python analysis use identical numbers.

## 1. Load the tables

1. Run the notebook; the CSVs are written to `outputs/powerbi/` (or `/kaggle/working/outputs/powerbi/`).
2. Power BI Desktop → **Get Data → Text/CSV** → load all six files.
3. In Power Query set types: keys = Whole Number, `Date` = Date, money columns = Fixed Decimal, `Discount` = Decimal (format as %).
4. Mark `DimDate` as a date table (**Table tools → Mark as date table → Date**).

## 2. Model

```mermaid
erDiagram
    FactSales }o--|| DimCustomer : CustomerKey
    FactSales }o--|| DimProduct : ProductKey
    FactSales }o--|| DimGeography : GeographyKey
    FactSales }o--|| DimShipMode : ShipModeKey
    FactSales }o--|| DimDate : "OrderDateKey (active)"
    FactSales }o--|| DimDate : "ShipDateKey (inactive)"
```

| Table | Grain | Rows | Key |
|---|---|---|---|
| FactSales | order line | 51,290 | RowID |
| DimCustomer | customer account (customer × country) | 15,707 | CustomerKey |
| DimProduct | product ID × name × category | 3,788 | ProductKey |
| DimGeography | market × region × country × state × city | 3,828 | GeographyKey |
| DimShipMode | ship mode | 4 | ShipModeKey |
| DimDate | calendar day 2012-01-01 to 2016-01-07 | 1,468 | DateKey (yyyymmdd) |

Relationships are one-to-many, single direction (dimension → fact). The ship-date relationship is inactive and activated with `USERELATIONSHIP` when needed.

## 3. DAX measures

```DAX
Total Sales      = SUM ( FactSales[Sales] )
Total Profit     = SUM ( FactSales[Profit] )
Profit Margin %  = DIVIDE ( [Total Profit], [Total Sales] )
Total Orders     = DISTINCTCOUNT ( FactSales[OrderID] )
Total Customers  = DISTINCTCOUNT ( FactSales[CustomerKey] )
Units Sold       = SUM ( FactSales[Quantity] )
Avg Order Value  = DIVIDE ( [Total Sales], [Total Orders] )

Gross Sales      = SUMX ( FactSales, DIVIDE ( FactSales[Sales], 1 - FactSales[Discount] ) )
Discount Amount  = [Gross Sales] - [Total Sales]
Effective Discount % = DIVIDE ( [Discount Amount], [Gross Sales] )

Loss Amount      = - CALCULATE ( [Total Profit], FactSales[Profit] < 0 )
Loss Line %      = DIVIDE ( CALCULATE ( COUNTROWS ( FactSales ), FactSales[Profit] < 0 ), COUNTROWS ( FactSales ) )
High Discount Loss Share % =
    DIVIDE (
        - CALCULATE ( [Total Profit], FactSales[Profit] < 0, FactSales[Discount] > 0.3 ),
        [Loss Amount]
    )

Shipping Cost    = SUM ( FactSales[ShippingCost] )
Shipping Cost %  = DIVIDE ( [Shipping Cost], [Total Sales] )
Avg Shipping Days = AVERAGE ( FactSales[ShippingDays] )

Sales PY         = CALCULATE ( [Total Sales], SAMEPERIODLASTYEAR ( DimDate[Date] ) )
Sales YoY %      = DIVIDE ( [Total Sales] - [Sales PY], [Sales PY] )
Sales YTD        = TOTALYTD ( [Total Sales], DimDate[Date] )
Sales 3M Avg     = AVERAGEX ( DATESINPERIOD ( DimDate[Date], MAX ( DimDate[Date] ), -3, MONTH ), CALCULATE ( [Total Sales] ) )

Orders by Ship Date = CALCULATE ( [Total Orders], USERELATIONSHIP ( FactSales[ShipDateKey], DimDate[DateKey] ) )

Repeat Customers =
    COUNTROWS (
        FILTER ( VALUES ( FactSales[CustomerKey] ), CALCULATE ( DISTINCTCOUNT ( FactSales[OrderID] ) ) > 1 )
    )
Repeat Rate %    = DIVIDE ( [Repeat Customers], [Total Customers] )

Product Sales Rank = RANKX ( ALL ( DimProduct[Product Name] ), [Total Sales], , DESC, DENSE )
```

## 4. KPI definitions

| KPI | Definition | Value 2012-2015 (notebook) |
|---|---|---|
| Revenue | Σ Sales (after discount) | $12.64M |
| Profit | Σ Profit | $1.47M |
| Profit margin | Profit / Revenue | 11.6% |
| Orders | distinct Order ID | 25,728 |
| Customers | distinct Customer Key | 15,707 |
| AOV | Revenue / Orders | $491 |
| Effective discount | (Gross − Net sales) / Gross sales | see dashboard |
| Loss line share | lines with Profit < 0 / all lines | 24.5% |
| High-discount loss share | loss on lines with discount > 30% / total loss | 88% |
| Repeat rate | customers with ≥ 2 orders / customers | 30.3% |
| Shipping cost % | Shipping cost / Revenue | by ship mode: ~8% Standard, ~17% Same Day / First Class |

"Late shipment rate" from the original report is not defined here: the data contains no promised delivery date, and shipping time is a fixed function of ship mode.

## 5. Suggested page changes

* **Overview:** add `High Discount Loss Share %` next to the profit card.
* **Product:** sub-category × discount band matrix with conditional formatting on `Profit Margin %` (mirrors notebook figure 16).
* **Customer:** import `outputs/tables/customer_rfm_scores.csv` and relate it to `DimCustomer[CustomerCode]` to slice by RFM segment and K-Means cluster.
