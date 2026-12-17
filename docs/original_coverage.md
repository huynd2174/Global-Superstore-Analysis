# Coverage of the Original Power BI Project

Every step and visual of the original project (`powerbi/22024528_NguyenDucHuy_GK.pbix`, write-up in `docs/powerbi_report_vi.md`) and where it now runs in the upgraded notebook. Nothing from the original was dropped; items marked *changed* are re-run in full and the change is explained next to them.

## ETL (Power Query) and model

| Original step | Where it runs now | Status |
|---|---|---|
| SalesData import from Excel | `load_raw()` (section 6) | same source file |
| Cleaning (nulls, duplicates) | `clean()` (section 8) | extended: 7 error types logged and validated |
| DimDateFull (2012-01-01 to 2016-02-01) | `dim_date_full()` | ported, 100% parity |
| DimProduct with Product Price Tier, Brand, Color, AverageSellingPrice | `dim_product()` (sections 10.12, 14.1) | ported, 100% parity; `BrandFromName` added |
| DimCustomer, DimGeography, DimShipMode, DimOrderPriority | `build_original_model()` | ported; `Customer Key` added |
| FactSales: keys, DiscountAmount_ETL, OriginalSales, ShippingDurationDays, IsLateShipment | `fact_sales()` | ported, 100% parity |
| DimCustomer[CustomerSegment] (DAX column) | `customer_segment()` (section 12.2) | ported, 100% parity; compared with RFM and K-Means |
| Relationships | `check_star_schema()` | integrity checked |

## DAX measures (46)

All scalar measures are evaluated per year and for all years in section 10.13 (`measures_by_year()`, table `original_measures_by_year.csv`): Revenue, Total Profit, Total Costs, Profit Margin %, Total Shipping Cost, Total Original Sales, Total Discount Amount, Total Orders, Total Quantity Sold, Average Quantity per Order, Total Customers, Sales SPLY, Sales YoY Growth %, Sales YTD, Total Late Shipments, Late Shipment Rate %, Sales/Profit of Top 5 Products, Overall Total Sales - All Time, New Customers Count, Sales/Profit from New Customers, Retained Customers Count, Average Sales per Order / per Customer, Average Shipping Duration Days, Profit per Order / per Customers, Average Sales per Transaction Day, Profit SPLY, Profit YOY Growth %, Current / Previous Year Profit. Per-entity measures (Product Sales Rank, Customer Profit Rank, % Product Sales of Category Total, TotalProfitByCustomer, PurchaseFrequency, LastPurchaseDate and the DimCustomer helper measures) appear in the page tables below. *Changed:* the four new/retained customer measures are shown both as the original DAX computes them and corrected (section 11, SQL 11).

Check against the original: `ASPTD` for Tables from the model data stored in the `.pbix` is $1,309.76, the value quoted in the original write-up.

## Report pages (section 10.13, `report_pages()`)

| Original page and visual | Recomputed as |
|---|---|
| Overview: KPI cards; revenue, profit and margin by year-quarter; revenue by segment, category, country, product line | `Overview` tables; figure 19 (two panels instead of a dual axis) |
| Product: Category > SubCategory > Product matrix with Sales, Profit, Margin, Quantity, ASPTD; top and bottom product lines by profit; profit treemap; revenue by colour and brand | `Product` tables; figure 20; section 10.12 for brand/colour on profit |
| Customer: sales and profit by segment; top 10 customers by profit; average order value histogram; purchase frequency by segment | `Customer` tables; figure 20 |
| Geographic: country map; revenue by country and market; profit by region; country table | `Geographic` tables; interactive map in section 10.10 |
| Discount: revenue and discount amount by category; revenue and margin by discount level; discount heatmap category × segment | `Discount` tables; figure 21 |
| Operations: orders and average sales per order by year-quarter; orders by weekday; shipping duration, late rate and cost by ship mode | `Operations` tables; figure 21. *Changed:* late-shipment rate is 0% after cleaning (it measured date errors) |

## Insights and recommendations

| Original | Where it is tested |
|---|---|
| 16 checkable statements | section 10.11: 12 hold, 4 do not |
| "Margin fluctuates by quarter; possible causes mix, promotions, costs" | section 10.14: mix explains little, rate moves with discount (r = -0.70) |
| Tables lose money; cut discounts above 30% | sections 10.4, 10.5, 12.5, 10.12 |
| Q4 strategy, weekday promotions, focus on Copiers/Phones | sections 10.2, 10.13, 16 |
