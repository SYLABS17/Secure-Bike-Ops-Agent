# End-To-End Business Use Case: Revenue Decline RCA

## Executive Summary

This end-to-end use case packages the RCA Agent as a complete business solution for investigating revenue decline using AdventureWorks data in a Azure Databricks Lakehouse. The scenario starts with an executive question, moves through governed data ingestion and AI-assisted root cause analysis, and ends with an actionable business report, pilot plan, and production operating model.

The target business outcome is to reduce recurring revenue variance investigation time from days to under one hour while increasing consistency, transparency, and auditability of RCA findings.

## Scenario Name

AdventureWorks Revenue Decline Investigation

## Business Question

Why did revenue decline in the current quarter compared with the previous quarter, and which territories, product categories, customers, or commercial drivers contributed most to the variance?

## Business Context

AdventureWorks leadership notices a revenue decline during the quarterly business review. The sales operations team needs to explain the change quickly enough to guide action before the next forecast cycle. Historically, this requires analysts to manually query order tables, export results to spreadsheets, slice by dimensions, and write an executive summary.

The RCA Agent changes that workflow by coordinating specialist agents and deterministic analysis tools over curated Lakehouse data.

## Stakeholders

| Stakeholder | Goal | Success Measure |
| --- | --- | --- |
| Chief Revenue Officer | Understand what caused the revenue gap | Clear top three drivers and recommended actions |
| Sales Operations | Identify territories and products requiring intervention | Ranked territory and product contribution analysis |
| Finance | Explain actuals versus baseline | Quantified variance with caveats |
| Product Management | See category and SKU-level impacts | Category and product underperformance summary |
| Data Analytics | Provide governed, repeatable RCA process | Reusable Lakehouse model, prompts, and tooling |
| Platform Engineering | Operate the agent safely | Secrets, telemetry, access controls, and deployment pattern |

## Current State Pain Points

- RCA is manual and analyst-dependent.
- Findings vary by analyst and query approach.
- Business leaders receive answers after the decision window has narrowed.
- Query logic and spreadsheet transformations are hard to audit.
- Data quality caveats are often discovered late.
- Reusable RCA patterns are not captured systematically.

## Future State

A business user asks the RCA Agent a natural-language question. The agent identifies the metric and period, retrieves governed Databricks data, generates hypotheses, runs deterministic analysis, validates findings, and produces an executive-ready report with evidence and recommendations.

## In-Scope Capabilities

- Revenue, order volume, unit volume, average selling price, and discount analysis.
- Quarter-over-quarter and month-over-month comparisons.
- Territory, product category, product subcategory, product, and customer breakdowns.
- Contribution analysis to quantify drivers of change.
- Pareto analysis to identify the vital few contributors.
- Anomaly detection to flag unusual outliers.
- Executive report generation with confidence and caveats.

## Out Of Scope For Initial Demo

- Automated writeback to CRM or ERP systems.
- Autonomous business action without human approval.
- Production personally identifiable information or sensitive customer data.
- Real-time streaming anomaly detection.
- Full causal inference without additional experimental or operational data.

## End-To-End Workflow

```text
1. Data owner loads AdventureWorks into Databricks Lakehouse.
2. Data engineer creates curated Delta tables and an RCA gold view.
3. Platform owner configures Azure AI Foundry agents and environment settings.
4. Business user asks: "Why did revenue decline quarter over quarter?"
5. Orchestrator identifies metric, periods, dimensions, and workflow.
6. Data Retrieval agent queries Databricks SQL warehouse or Databricks SQL.
7. Hypothesis Generator proposes likely root-cause families.
8. RCA Analyst runs contribution, Pareto, and anomaly analysis.
9. Validator checks data quality, sample size, and unsupported claims.
10. Insight Synthesizer connects patterns into business implications.
11. Report Generator produces the final RCA brief.
12. Business owner reviews actions and assigns follow-up owners.
13. Analytics owner logs feedback and improves prompts, schema, or tools.
```

## Data Requirements

### Source Tables

| Table | Required | Business Purpose |
| --- | --- | --- |
| Sales order header | Yes | Revenue, customer, order date, territory, order-level totals |
| Sales order detail | Yes | Product, quantity, unit price, discount, line total |
| Product | Yes | Product-level details and hierarchy keys |
| Product category | Yes | Category-level RCA |
| Product subcategory | Yes | Subcategory-level RCA |
| Customer | Recommended | Customer-level RCA |
| Sales territory | Yes | Geography and region RCA |
| Date dimension | Recommended | Standardized period comparison |

### Gold View

A business-friendly view such as `adventureworks_sales_rca` should expose the joined grain required for common analysis:

- Order ID.
- Order date.
- Customer ID.
- Territory name and group.
- Product, subcategory, and category.
- Quantity.
- Unit price.
- Discount.
- Line total.
- Order total.

## Success Metrics

| Metric | Baseline | Target |
| --- | --- | --- |
| Time to first RCA report | 1-3 business days | 15-60 minutes |
| Percent of findings with quantified evidence | Inconsistent | 90 percent or higher |
| Manual spreadsheet steps | High | Reduced by 70 percent or higher |
| Reusable analysis workflow | Low | Standardized workflow for recurring reviews |
| Stakeholder satisfaction | Not measured | 4 out of 5 or higher after pilot |
| Query/report auditability | Low | Queries, assumptions, caveats, and outputs captured |

## Business Value Hypothesis

If the RCA Agent reduces six recurring monthly investigations from 12 hours to 3 hours each, it saves 648 analyst hours per year. At a fully loaded analyst cost of 90 USD per hour, productivity value is 58,320 USD per year. Faster action on one major revenue issue can add significantly more value by reducing decision latency.

## Demo User Journey

1. Executive opens the Streamlit app.
2. Executive selects the "Revenue decline investigation" scenario.
3. Executive enters or confirms the business question.
4. App validates configuration and Databricks connectivity.
5. RCA Agent retrieves revenue by period and dimension.
6. RCA Agent returns top drivers and supporting metrics.
7. Executive reviews recommended actions.
8. Analyst exports or copies the RCA brief into a business review deck.

## Sample Prompt

```text
Investigate why AdventureWorks revenue declined in the current quarter compared with the previous quarter. Quantify the variance by territory, product category, product subcategory, and customer. Identify the top root causes, explain the evidence, state confidence and caveats, and recommend actions for sales operations and product management.
```

## Expected RCA Output Structure

```text
Executive Summary
Top Root Causes
Evidence Table
Contribution Analysis
Anomaly Review
Confidence And Caveats
Recommended Actions
Follow-Up Measurement Plan
```

## Human Approval Points

Human review is required before:

- Sending findings to executives.
- Taking sales, pricing, product, or customer action.
- Changing production prompts or data access rules.
- Onboarding new enterprise data domains.
- Expanding the system to sensitive or regulated data.

## Production Readiness Criteria

- No live secrets in source control.
- Approved Lakehouse views and schema registry.
- Read-only Databricks access for runtime identity.
- Query row limits, timeouts, and blocked write operations.
- Application Insights or equivalent telemetry.
- Tested analytics calculations with known fixtures.
- Prompt regression tests for common RCA scenarios.
- Documented support owner and escalation path.

## Deliverables In This Repository

| Deliverable | Location |
| --- | --- |
| Comprehensive README | `README.md` |
| Architecture document | `docs/architecture.md` |
| Approach and tradeoffs | `docs/approach.md` |
| Business case | `docs/BUSINESS_CASE.md` |
| End-to-end use case | `docs/E2E_BUSINESS_USE_CASE.md` |
| Demo runbook | `docs/DEMO_RUNBOOK.md` |
| Pilot and operating plan | `docs/PILOT_AND_OPERATING_PLAN.md` |
| Sample RCA report | `examples/sample_rca_report.md` |
| Scenario definition | `examples/adventureworks_revenue_decline_scenario.json` |

## Recommended Next Step

Run the demo with AdventureWorks in Databricks, capture stakeholder feedback, then convert one real recurring business review question into a controlled production pilot.
