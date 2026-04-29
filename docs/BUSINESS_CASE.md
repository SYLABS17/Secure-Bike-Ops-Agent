# RCA Agent Business Case: AdventureWorks Lakehouse

## Executive Summary

The RCA Agent gives business and operations teams a repeatable way to answer why a metric moved, using Azure AI Foundry agents and governed data in a Microsoft Fabric Lakehouse. The first concrete implementation uses AdventureWorks sales, product, customer, geography, and date data loaded into a Fabric Lakehouse. This creates a safe demonstration environment that mirrors real enterprise analytics workflows without exposing production data.

The business case is to reduce the time required to investigate revenue, margin, order volume, customer churn, and product performance anomalies. Instead of analysts spending hours or days manually slicing dimensions, the agent generates hypotheses, queries the Lakehouse, quantifies drivers, ranks likely root causes, and drafts an executive-ready report.

## Business Problem

Business leaders commonly ask questions such as:

- Why did revenue fall in a region this month?
- Which product categories caused margin erosion?
- Did volume, price, mix, customer segment, or territory drive the variance?
- Are changes statistically meaningful or normal seasonality?
- What actions should sales, supply chain, pricing, or marketing take next?

Traditional analysis is slow because the work is fragmented across dashboards, SQL notebooks, spreadsheets, and tribal knowledge. RCA usually requires repeated handoffs between business users, BI developers, data engineers, and analysts. The result is delayed action, inconsistent methodology, and limited auditability.

## Proposed Solution

Deploy the RCA Agent as an AI-assisted investigation layer over a Fabric Lakehouse. The agent uses:

- Microsoft Fabric Lakehouse for curated Delta tables and SQL analytics access.
- AdventureWorks as the first validated dataset for sales RCA scenarios.
- Azure AI Foundry for the multi-agent reasoning workflow.
- Fabric SQL endpoint or Fabric Data Agent for governed data retrieval.
- Python analytics tools for contribution, Pareto, anomaly, and trend analysis.
- Optional Application Insights for tracing, latency, and token monitoring.

## Concrete Demonstration Scenario

Use AdventureWorks to simulate a business review question:

> Revenue declined 12 percent in the current quarter compared with the previous quarter. Identify the primary root causes by territory, product category, customer segment, and order channel, then recommend corrective actions.

Expected agent workflow:

1. Parse the metric, baseline period, comparison period, and requested dimensions.
2. Generate hypotheses such as territory weakness, product mix shift, lower average order value, customer segment attrition, discounting, or stock availability proxy signals.
3. Query AdventureWorks fact and dimension tables from the Lakehouse.
4. Calculate variance contribution by dimension.
5. Apply Pareto analysis to identify the small set of drivers explaining most of the decline.
6. Compare current values with historical patterns to separate anomalies from seasonality.
7. Produce ranked root causes with quantified evidence.
8. Recommend actions, owners, expected impact, and follow-up measurements.

## Target Users

- Sales operations leaders investigating bookings, revenue, and territory performance.
- Finance analysts explaining forecast variance and margin movement.
- Product managers reviewing category and SKU performance.
- Customer success teams identifying churn or retention drivers.
- Data and analytics teams standardizing RCA methodology.
- Executives needing concise, evidence-backed summaries.

## Data Foundation: Adding AdventureWorks To A Fabric Lakehouse

### Lakehouse Goal

Create a Fabric Lakehouse named `RCAAdventureWorksLH` and load AdventureWorks data as Delta tables that can be queried through the Lakehouse SQL analytics endpoint. The dataset should support revenue, order, product, customer, territory, and date analyses.

### Recommended Tables

Load the following core tables first:

| Layer | Table | Purpose |
| --- | --- | --- |
| Fact | `adventureworks_sales_order_header` | Order-level revenue, date, territory, customer, and salesperson measures |
| Fact | `adventureworks_sales_order_detail` | Line-level product, quantity, unit price, discount, and line total measures |
| Dimension | `adventureworks_product` | Product, SKU, cost, list price, and product hierarchy keys |
| Dimension | `adventureworks_product_category` | Category-level product grouping |
| Dimension | `adventureworks_product_subcategory` | Subcategory-level product grouping |
| Dimension | `adventureworks_customer` | Customer-level segmentation and account attributes |
| Dimension | `adventureworks_sales_territory` | Region, country, and territory grouping |
| Dimension | `adventureworks_date` | Calendar attributes for period comparison |

### Lakehouse Setup Steps

1. Open Microsoft Fabric and create or select a workspace with Fabric capacity.
2. Create a Lakehouse named `RCAAdventureWorksLH`.
3. Upload AdventureWorks source files into the Lakehouse `Files/adventureworks/raw` folder. CSV or Parquet are both acceptable for the demo.
4. Create a notebook attached to the Lakehouse.
5. Read the raw files, standardize column names, cast types, and write Delta tables into the Lakehouse `Tables` area.
6. Open the Lakehouse SQL analytics endpoint and confirm each table is queryable.
7. Capture the SQL endpoint host and Lakehouse database name for `.env`.
8. Grant the RCA Agent identity read access to the workspace and Lakehouse.

### Example Fabric Notebook Pattern

```python
from pyspark.sql import functions as F

lakehouse_root = "Files/adventureworks/raw"

tables = {
    "SalesOrderHeader.csv": "adventureworks_sales_order_header",
    "SalesOrderDetail.csv": "adventureworks_sales_order_detail",
    "Product.csv": "adventureworks_product",
    "ProductCategory.csv": "adventureworks_product_category",
    "ProductSubcategory.csv": "adventureworks_product_subcategory",
    "Customer.csv": "adventureworks_customer",
    "SalesTerritory.csv": "adventureworks_sales_territory",
}

def normalize_columns(df):
    for column in df.columns:
        normalized = column.strip().replace(" ", "_").replace("-", "_").lower()
        df = df.withColumnRenamed(column, normalized)
    return df

for source_file, target_table in tables.items():
    df = spark.read.option("header", True).option("inferSchema", True).csv(f"{lakehouse_root}/{source_file}")
    df = normalize_columns(df)
    df = df.withColumn("ingested_at_utc", F.current_timestamp())
    df.write.mode("overwrite").format("delta").saveAsTable(target_table)
```

### Example Date Dimension

```python
from pyspark.sql import functions as F

dates = (
    spark.sql("SELECT sequence(to_date('2011-01-01'), to_date('2014-12-31'), interval 1 day) AS dates")
    .select(F.explode("dates").alias("date"))
    .withColumn("date_key", F.date_format("date", "yyyyMMdd").cast("int"))
    .withColumn("year", F.year("date"))
    .withColumn("quarter", F.quarter("date"))
    .withColumn("month", F.month("date"))
    .withColumn("month_name", F.date_format("date", "MMMM"))
    .withColumn("week_of_year", F.weekofyear("date"))
)

dates.write.mode("overwrite").format("delta").saveAsTable("adventureworks_date")
```

### Example Gold View For RCA

Create a business-friendly view for the agent so most RCA questions start from one semantic surface.

```sql
CREATE OR ALTER VIEW adventureworks_sales_rca AS
SELECT
    h.salesorderid,
    h.orderdate,
    h.duedate,
    h.shipdate,
    h.customerid,
    h.territoryid,
    t.name AS territory_name,
    t.countryregioncode,
    t.group AS territory_group,
    d.productid,
    p.name AS product_name,
    pc.name AS category_name,
    ps.name AS subcategory_name,
    d.orderqty,
    d.unitprice,
    d.unitpricediscount,
    d.linetotal,
    h.subtotal,
    h.taxamt,
    h.freight,
    h.totaldue
FROM adventureworks_sales_order_header h
JOIN adventureworks_sales_order_detail d
    ON h.salesorderid = d.salesorderid
LEFT JOIN adventureworks_sales_territory t
    ON h.territoryid = t.territoryid
LEFT JOIN adventureworks_product p
    ON d.productid = p.productid
LEFT JOIN adventureworks_product_subcategory ps
    ON p.productsubcategoryid = ps.productsubcategoryid
LEFT JOIN adventureworks_product_category pc
    ON ps.productcategoryid = pc.productcategoryid;
```

### Environment Configuration

Use placeholders in committed files and real values only in local secret stores or deployment settings.

```env
FABRIC_SQL_ENDPOINT=<workspace-or-sql-endpoint>.datawarehouse.fabric.microsoft.com
FABRIC_DATABASE_NAME=RCAAdventureWorksLH
FABRIC_TABLE_PREFIX=adventureworks_
FABRIC_TENANT_ID=<tenant-id>
FABRIC_CLIENT_ID=<service-principal-client-id>
FABRIC_CLIENT_SECRET=<service-principal-secret>
```

For production, store `FABRIC_CLIENT_SECRET` and AI keys in Azure Key Vault or Azure Container Apps secret references. Prefer managed identity where supported.

## RCA Measures And Dimensions

Primary measures:

- Revenue: `SUM(linetotal)` or `SUM(totaldue)` depending on order versus line-level analysis.
- Units: `SUM(orderqty)`.
- Average selling price: `SUM(linetotal) / SUM(orderqty)`.
- Discount rate: weighted average of `unitpricediscount`.
- Order count: `COUNT(DISTINCT salesorderid)`.
- Customer count: `COUNT(DISTINCT customerid)`.

Core dimensions:

- Time: year, quarter, month, week, date.
- Product: category, subcategory, product.
- Geography: territory group, country or region, territory.
- Customer: customer ID and any available customer attributes.
- Commercial drivers: unit price, discount, quantity, freight, tax.

## Example Business Questions

- Why did total revenue decline quarter over quarter?
- Which territories contributed the most to the revenue gap?
- Was the decline driven by volume, price, discounting, or mix?
- Which product categories explain 80 percent of the variance?
- Are specific customer groups reducing order frequency?
- Did a territory recover after the anomaly or continue deteriorating?

## Expected Benefits

| Benefit | Baseline | Target With RCA Agent |
| --- | --- | --- |
| Time to first quantified root cause | 1-3 business days | 15-60 minutes |
| Manual SQL and spreadsheet cycles | High | Reduced through guided queries |
| RCA consistency | Analyst-dependent | Standardized investigation framework |
| Executive reporting | Manual summary creation | Drafted automatically with evidence |
| Auditability | Scattered notes and dashboards | Traceable prompts, queries, and findings |

## ROI Model

Illustrative annual value calculation:

- 6 recurring business metric investigations per month.
- 12 analyst hours per investigation reduced to 3 hours.
- 9 hours saved per investigation.
- 648 analyst hours saved per year.
- At $90 fully loaded hourly cost, productivity savings equal $58,320 per year.
- If faster RCA improves one revenue issue by $100,000 annually through earlier action, total benefit exceeds $158,000 per year before platform reuse.

The larger value comes from faster decisions. A sales, pricing, or supply issue acted on in the same week can materially outperform a retrospective monthly explanation.

## Implementation Plan

| Phase | Duration | Outcome |
| --- | --- | --- |
| 1. Secure repository | 1 day | Secrets scrubbed, placeholders committed, GitHub repo created |
| 2. Lakehouse demo build | 1-2 days | AdventureWorks loaded into Fabric Delta tables |
| 3. RCA semantic layer | 1 day | Gold view and schema registry aligned to agent questions |
| 4. Agent configuration | 1-2 days | Azure AI Foundry agents connected to Lakehouse access pattern |
| 5. Demo validation | 1 day | Known RCA scenarios tested against AdventureWorks |
| 6. Production pilot | 2-4 weeks | One real business domain onboarded with governed data |

## Security And Governance

- Never commit `.env` files containing live secrets.
- Use `.env.example` for placeholders only.
- Rotate any key that was previously stored in local files.
- Use least-privilege read access for the Fabric identity.
- Store production secrets in Key Vault, managed identity, or deployment secret references.
- Log queries and agent runs without logging full secret values.
- Mask tenant, subscription, workspace, and endpoint values in shared demos unless disclosure is approved.

## Success Metrics

- Time from question to first RCA report.
- Percent of RCA conclusions with quantified contribution evidence.
- Number of manual analyst steps removed.
- Business-user satisfaction with report clarity.
- Reduction in recurring unresolved variance questions.
- Query success rate against Fabric SQL endpoint.
- Agent run cost per investigation.

## Go-Live Recommendation

Start with AdventureWorks in Fabric to prove the workflow, then onboard one controlled internal dataset such as sales pipeline, support incidents, order fulfillment, or finance variance. Keep the production pilot narrow: one business owner, one metric family, one Lakehouse domain, and a small set of approved dimensions. Expand after the RCA reports are trusted, repeatable, and measurable.