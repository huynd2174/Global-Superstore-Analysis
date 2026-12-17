# Data Dictionary

Grain: one row per **order line** (one product within one order). Raw columns are listed with their cleaned type and the rule applied; derived columns follow.

## Source columns

| Column | Clean type | Description | Cleaning |
|---|---|---|---|
| Row ID | int | Unique line identifier | 512 repeated IDs removed (identical rows) |
| Order ID | str | `<country code>-<year>-<customer code>-<Excel date serial>` | whitespace stripped |
| Order Date | date | Order date | replaced by the date encoded in the Order ID (fixes 115 day/month swaps) |
| Ship Date | date | Shipment date | day/month swapped when the lag is outside 0-7 days (122 rows) |
| Ship Mode | category | Same Day, First Class, Second Class, Standard Class | case unified |
| Customer ID | str | Source customer ID; US IDs add a regional digit | whitespace stripped; **not** used as customer key |
| Customer Name | str | Customer name (synthetic, reused across countries) | – |
| Segment | category | Consumer, Corporate, Home Office | case unified |
| Postal Code | float | US postal code; missing outside the US (80.5% of rows) | kept as-is, unused |
| City, State, Country | category | Location of the customer | case unified, whitespace stripped |
| Region | category | 23 sales regions (e.g. Western Europe, Central US) | case unified |
| Market | category | Africa, Asia Pacific, Europe, LATAM, USCA | – |
| Product ID | str | Product identifier | whitespace stripped |
| Category | category | Furniture, Office Supplies, Technology | case unified |
| Sub-Category | category | 17 sub-categories | case unified |
| Product Name | str | Product description | whitespace stripped |
| Sales | float (USD) | Line revenue after discount | text parsed; 4 corrupted cells rebuilt |
| Quantity | int | Units | text parsed; 4 corrupted cells set to the median |
| Discount | float (0-0.85) | Discount rate applied to the line | text parsed, rounded to 3 decimals |
| Profit | float (USD) | Line profit | text parsed; 2 corrupted cells rebuilt |
| Shipping Cost | float (USD) | Shipping cost of the line | text parsed |
| Order Priority | category | Critical, High, Medium, Low | – |

## Derived columns

| Column | Definition |
|---|---|
| Customer Key | 3rd segment of the Order ID (customer + country), e.g. `AB10015140`. 15,707 accounts; 793 in the US |
| Order Year / Month / Quarter | from Order Date |
| Weekday | day name of Order Date |
| Shipping Days | Ship Date − Order Date, in days (0-7) |
| Gross Sales | Sales / (1 − Discount): list value before discount |
| Discount Amount | Gross Sales − Sales |
| Profit Margin | Profit / Sales |
| Is Loss | Profit < 0 |
| Discount Band | 0%, 1-10%, 11-20%, 21-30%, 31-50%, >50% |
| Unit Price | Gross Sales / Quantity |

## SQL table `sales`

The DuckDB table uses snake_case names of the columns above (`order_id`, `order_date`, `customer_key`, `sub_category`, `sales`, `profit`, `discount`, `shipping_cost`, `order_year`, `shipping_days`, …). See `SQL_COLUMNS` in `src/superstore/sql_runner.py`.
