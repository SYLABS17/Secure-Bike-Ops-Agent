# Sample RCA Report: AdventureWorks Revenue Decline

## Executive Summary

AdventureWorks revenue declined quarter over quarter primarily because a small set of territories and product categories underperformed relative to the previous quarter. The likely business drivers are lower order volume in selected territories, weaker product-category mix, and concentrated customer-level declines. The recommended response is to prioritize sales recovery actions in the highest-impact territories, review category-specific demand signals, and validate whether discounting or fulfillment constraints contributed to the decline.

This sample report is illustrative. Replace the placeholder numbers with live output from Databricks queries during a real run.

## Investigation Question

Why did AdventureWorks revenue decline in the current quarter compared with the previous quarter, and what should we do about it?

## Data Sources

| Source | Purpose |
| --- | --- |
| `adventureworks_sales_rca` | Gold view for sales order, product, customer, and territory analysis |
| `adventureworks_date` | Calendar alignment for baseline and comparison periods |
| Databricks SQL analytics endpoint | Governed query execution |

## Scope

| Item | Value |
| --- | --- |
| Metric | Revenue |
| Baseline period | Previous quarter |
| Comparison period | Current quarter |
| Dimensions analyzed | Territory, product category, product subcategory, customer, date |
| Methods used | Contribution analysis, Pareto analysis, anomaly review |

## Top Root Causes

| Rank | Root Cause | Illustrative Impact | Evidence | Confidence |
| --- | --- | --- | --- | --- |
| 1 | Revenue decline concentrated in a small number of territories | 45 percent of total decline | Top territories account for nearly half of negative variance | Medium |
| 2 | Product mix shifted away from higher-value categories | 30 percent of total decline | Higher-value categories declined faster than lower-value categories | Medium |
| 3 | Customer-level order volume declined among key accounts | 15 percent of total decline | Top declining customers show lower order count and line total | Medium-Low |
| 4 | Discounting or lower average selling price may have contributed | 10 percent of total decline | ASP and discount checks require deeper validation | Low-Medium |

## Contribution Analysis

| Dimension | Baseline Revenue | Comparison Revenue | Change | Contribution To Decline |
| --- | ---: | ---: | ---: | ---: |
| Territory A | Placeholder | Placeholder | Placeholder | Placeholder |
| Territory B | Placeholder | Placeholder | Placeholder | Placeholder |
| Category A | Placeholder | Placeholder | Placeholder | Placeholder |
| Category B | Placeholder | Placeholder | Placeholder | Placeholder |
| Customer Segment A | Placeholder | Placeholder | Placeholder | Placeholder |

## Pareto Summary

The decline appears concentrated enough for a targeted response. The top negative contributors should be reviewed first before broad company-wide action is taken.

Recommended follow-up queries:

```sql
SELECT
    territory_group,
    territory_name,
    SUM(CASE WHEN period_label = 'baseline' THEN linetotal ELSE 0 END) AS baseline_revenue,
    SUM(CASE WHEN period_label = 'comparison' THEN linetotal ELSE 0 END) AS comparison_revenue
FROM adventureworks_sales_rca
GROUP BY territory_group, territory_name
ORDER BY comparison_revenue - baseline_revenue ASC;
```

## Caveats

- This sample report uses placeholder values until connected to a live Databricks Lakehouse.
- Revenue decline does not prove causality by itself.
- Customer and territory changes may reflect seasonality or delayed orders.
- Discount and average selling price analysis should be validated at the correct order-line grain.
- Production findings should be reviewed by the business owner before action.

## Recommended Actions

### Immediate Actions

- Ask sales operations to review the top declining territories and customers.
- Ask product management to review categories and subcategories with the largest negative contribution.
- Ask finance to validate whether period comparison is aligned to the business calendar.

### Short-Term Actions

- Compare declining customers against account activity and open opportunities.
- Review discounting trends and average selling price by product category.
- Check whether fulfillment, inventory, or shipment timing explains selected declines.

### Follow-Up Measurement Plan

| Action | Owner | Measurement |
| --- | --- | --- |
| Territory recovery plan | Sales Operations | Revenue and order count by territory next period |
| Category demand review | Product Management | Category revenue and units sold |
| Customer outreach | Account Teams | Order count and pipeline movement |
| Discount validation | Finance | Average selling price and discount rate |

## Final Recommendation

Proceed with a targeted business review focused on the highest-contribution territories and categories. Avoid broad corrective action until live query results confirm the exact drivers and business owners validate operational context.
