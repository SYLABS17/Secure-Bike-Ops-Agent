# RCA DB Business Case

## Executive Summary

`RCA DB` adds a Neo4j graph database layer to the RCA Agent so root-cause findings become connected, auditable, and reusable business knowledge. Instead of producing only a point-in-time report, each investigation can preserve the relationships between metric changes, suspected drivers, evidence, owners, recommended actions, and follow-up outcomes.

The business case is stronger than a standalone RCA report because the graph becomes institutional memory. Future investigations can reuse prior driver patterns, compare similar incidents, and show why a recommendation was made.

## Business Problem

Many RCA workflows end with a slide, spreadsheet, or chat summary. Those artifacts answer a question once, but they do not reliably preserve:

- Which evidence supported each conclusion.
- Which business owner accepted each recommendation.
- Which action was created from the finding.
- Whether the action resolved the metric issue.
- Whether similar issues happened before.
- Which data sources and agent steps were used.

This creates repeated analysis work and weakens auditability.

## Proposed Solution

Create a Neo4j `RCA DB` that stores RCA investigations as a business graph:

```text
Business Question -> Observation -> Driver -> Evidence -> Recommendation -> Action -> Owner
```

The first E2E demo uses synthetic revenue decline data. Production deployments can connect the same model to Databricks, CRM, ERP, support, supply chain, or finance data.

## Target Users

| User | Value |
| --- | --- |
| Executives | See the top drivers and recommended actions with evidence |
| Analysts | Reuse prior RCA patterns and reduce repeated manual investigation |
| Sales Operations | Track root causes to account and territory actions |
| Finance | Preserve assumptions, caveats, and variance explanation lineage |
| Data Teams | Separate numeric aggregation from relationship reasoning |
| Platform Teams | Govern access, write patterns, and investigation history |

## Value Drivers

| Value Driver | Expected Impact |
| --- | --- |
| Faster RCA discovery | Analysts start from known patterns and connected evidence |
| Better explainability | Every report can trace conclusions back to evidence |
| Better accountability | Recommendations connect to owners and actions |
| Reusable knowledge | Past RCA cases become searchable graph memory |
| Improved governance | Data sources, agents, reports, and caveats are captured |
| Better cross-functional alignment | Business teams see the same connected RCA context |

## ROI Hypothesis

Assume an organization runs 8 recurring metric investigations per month. If each investigation currently takes 10 analyst hours and RCA DB reduces that by 40 percent, the monthly time savings is 32 hours. At a fully loaded analyst cost of 90 USD per hour, direct productivity value is 2,880 USD per month or 34,560 USD per year.

The larger value comes from faster action on revenue, margin, churn, service, or supply-chain issues. If graph-assisted RCA helps recover or protect even one material business issue earlier, the business impact can exceed direct productivity savings.

## Why This Is Not Just Synthetic Data

The initial graph package uses synthetic data so it can be safely published and demonstrated. The data is not the product. The product is the repeatable graph model and workflow for representing RCA knowledge.

Synthetic graph data lets stakeholders inspect:

- The shape of the RCA knowledge graph.
- How evidence supports root causes.
- How recommendations connect to owners and actions.
- How an executive report can be audited.
- How future production data can fit the same model.

## E2E Business Scenario

The demo scenario is a quarter-over-quarter revenue decline:

```text
Why did revenue decline in FY2025 Q4 compared with FY2025 Q3, and what should the business do next?
```

The synthetic graph includes:

- Revenue metric.
- Baseline and comparison periods.
- One investigated observation.
- Five modeled drivers.
- Evidence for each driver.
- Recommendations, owners, and actions.
- Agent and data-source participation.
- Executive report traceability.

## Success Metrics

| Metric | Target |
| --- | --- |
| Demo setup time | Under 30 minutes in Neo4j Aura |
| RCA path traceability | 100 percent of recommendations linked to drivers and evidence |
| Stakeholder comprehension | Business audience can explain the RCA path after demo |
| Reusable graph model | At least three additional RCA scenarios fit the same labels and relationships |
| Production pilot readiness | One real metric investigation mapped to RCA DB schema |

## Pilot Plan

1. Load the synthetic RCA DB graph.
2. Run the saved query pack in Aura Explorer.
3. Validate the graph model with business and analytics owners.
4. Select one real recurring RCA question.
5. Map real data sources to `Metric`, `Observation`, `Driver`, `Evidence`, and `Recommendation`.
6. Add controlled writeback from the RCA Agent to Neo4j.
7. Review security, retention, and access policies.
8. Run a two-week pilot with analyst review.

## Recommended Decision

Proceed with `RCA DB` as the graph memory and explainability layer for the RCA Agent. Keep Databricks or SQL systems responsible for heavy metric aggregation, and use Neo4j for relationship reasoning, traceability, pattern reuse, and business accountability.
