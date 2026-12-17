# Executive Summary: Global Superstore 2012-2015

**Scope.** 51,290 cleaned order lines, 25,728 orders, 15,707 customer accounts, 165 countries. All figures are reproduced by `notebooks/00_complete_analysis.ipynb` and stored in `reports/metrics/key_metrics.json`.

## Situation

Revenue grew 23.9% a year, from $2.26M (2012) to $4.30M (2015), for a 4-year total of $12.64M and $1.47M profit. Margin stayed between 11.0% and 12.0% every year: the business grew by selling more, not by selling better.

## Three findings that matter

1. **Deep discounts destroy the margin.** Lines without discount earn 25.3%; margin turns negative above 20% discount. Lines discounted above 30% are 20% of lines but 88% of the $0.92M lost on loss-making lines. 31 countries are loss-making overall; they give a 49% average discount versus 1.4% elsewhere.
2. **Most customers buy once.** 70% of customer accounts ordered once in four years; only 19% reorder within 365 days. Champions (8.7% of accounts) produce 29% of revenue; At Risk accounts once produced 23%.
3. **Market size ≠ market quality.** Asia Pacific is the largest market (32% of revenue) but has the lowest margin (10.0%) and highest discount (18%); Europe earns 13.7% with a 9% discount.

## Recommendations

| Priority | Action | How to validate |
|---|---|---|
| 1 | Cap standard discounts at 20% (lower for Supplies), approval above | staggered roll-out by market, compare margin and volume |
| 2 | Country-level discount rules, starting with the 31 loss-making countries and Asia Pacific | before/after margin per country |
| 3 | 90-day second-purchase programme and At Risk win-back | random holdout group |
| 4 | Protect class-A product availability; re-price 222 loss-making A items | margin of A items |
| 5 | Reserve premium shipping (~17% of revenue) for high-margin orders | shipping cost % |
| 6 | Plan Q4 (34% of revenue) on the seasonal forecast (11.9% WAPE on a held-out year) | monthly forecast error |

## Caveats

The data is a synthetic teaching dataset; findings are associations, not measured causal effects; no cost-of-goods or inventory data is available.
