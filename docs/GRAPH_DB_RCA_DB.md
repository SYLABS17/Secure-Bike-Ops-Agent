# RCA DB Graph Database Design

## Purpose

`RCA DB` is the Neo4j graph database package for the RCA Agent. It models a root-cause investigation as a connected business graph instead of a flat table or standalone report.

The goal is to make RCA findings traceable from executive question to metric, observation, driver, evidence, recommendation, action owner, and follow-up action.

## Why Neo4j For RCA

A graph database is useful when the investigation depends on relationships:

- Which drivers explain this observation?
- Which evidence supports each driver?
- Which recommendations address the highest-impact drivers?
- Which business owners are accountable for follow-up?
- Which agents, data sources, and reports participated in the investigation?
- Which previous incidents resemble this one?

Relational and Lakehouse tables remain useful for numeric aggregation. Neo4j adds relationship-first reasoning and explainability.

## Graph Model

```text
(:Metric)<-[:MEASURES]-(:Observation)-[:BASELINE_PERIOD]->(:TimePeriod)
(:Observation)-[:COMPARISON_PERIOD]->(:TimePeriod)
(:Driver)-[:EXPLAINS]->(:Observation)
(:Driver)-[:CONCENTRATED_IN]->(:Segment)
(:Evidence)-[:SUPPORTS]->(:Driver)
(:Hypothesis)-[:TESTS]->(:Driver)
(:Recommendation)-[:ADDRESSES]->(:Driver)
(:Recommendation)-[:OWNED_BY]->(:Owner)
(:Action)-[:IMPLEMENTS]->(:Recommendation)
(:Agent)-[:PARTICIPATES_IN]->(:Observation)
(:DataSource)-[:PROVIDES_EVIDENCE_FOR]->(:Observation)
(:Report)-[:SUMMARIZES]->(:Observation)
(:Report)-[:INCLUDES]->(:Recommendation)
```

## Core Node Labels

| Label | Purpose |
| --- | --- |
| `Metric` | Business metric under investigation, such as revenue |
| `TimePeriod` | Baseline and comparison periods |
| `Observation` | Detected business change or anomaly |
| `Driver` | Candidate or validated root-cause driver |
| `Segment` | Territory, product category, customer segment, or other slice |
| `Hypothesis` | Testable RCA hypothesis |
| `Evidence` | Quantitative or qualitative support for a driver |
| `Recommendation` | Proposed business response |
| `Action` | Concrete follow-up task |
| `Owner` | Business team accountable for action |
| `Agent` | RCA workflow participant |
| `DataSource` | Source system or governed dataset |
| `Report` | Executive RCA artifact |

## Core Relationship Types

| Relationship | Meaning |
| --- | --- |
| `MEASURES` | Observation is about a metric |
| `BASELINE_PERIOD` | Observation compares against a baseline period |
| `COMPARISON_PERIOD` | Observation occurred in the comparison period |
| `EXPLAINS` | Driver explains an observation with impact and confidence |
| `CONCENTRATED_IN` | Driver is localized to a segment |
| `SUPPORTS` | Evidence supports a driver |
| `TESTS` | Hypothesis tests a driver |
| `ADDRESSES` | Recommendation addresses a driver |
| `OWNED_BY` | Recommendation is assigned to a business owner |
| `IMPLEMENTS` | Action implements a recommendation |
| `PARTICIPATES_IN` | Agent participates in an investigation |
| `PROVIDES_EVIDENCE_FOR` | Data source supports an observation |
| `SUMMARIZES` | Report summarizes an observation |
| `INCLUDES` | Report includes recommendations |

## Synthetic Demo Dataset

The seed dataset models a revenue decline investigation:

- Metric: Revenue.
- Observation: FY2025 Q4 revenue declined versus FY2025 Q3.
- Modeled impact: revenue declined from 12.8M USD to 11.24M USD.
- Top drivers:
  - North America order volume decline.
  - Product mix shifted away from high-value bikes.
  - Enterprise account order delays.
  - Increased component discounting.
  - Pacific growth partially offset the decline.

All values are synthetic placeholders suitable for demos and documentation.

## Setup Files

| File | Purpose |
| --- | --- |
| `graph/neo4j/schema.cypher` | Constraints and indexes |
| `graph/neo4j/seed_synthetic_rca_db.cypher` | Synthetic RCA DB graph data |
| `graph/neo4j/rca_db_queries.cypher` | Demo query pack |
| `graph/neo4j/aura_saved_queries.py` | Aura saved-query helper |
| `graph/neo4j/load_rca_db.py` | Optional Python loader |
| `requirements-neo4j.txt` | Optional Neo4j Python dependency |

## How The RCA Agent Uses The Graph

The RCA Agent can use `RCA DB` as an explainability and memory layer:

1. Store the investigation observation.
2. Link metric, period, and segment context.
3. Add candidate drivers and confidence scores.
4. Attach evidence from Databricks, SQL, files, or human input.
5. Connect recommendations and owners.
6. Produce a report that is traceable back to evidence.
7. Retain historical investigations for pattern reuse.

## Architecture Tradeoffs

| Choice | Benefit | Tradeoff |
| --- | --- | --- |
| Neo4j for RCA relationships | Excellent traceability and path queries | Numeric aggregations still belong in SQL/Lakehouse tools |
| Synthetic seed data | Safe to publish and demo | Does not prove production accuracy |
| Explicit RCA labels and relationships | Easy for business stakeholders to inspect | Requires schema discipline as use cases expand |
| Separate graph package | Keeps graph concerns modular | Needs integration work for live runtime writes |
| Saved Cypher queries | Fast Aura demo experience | Queries should become app/API features for production |

## Production Hardening

Before production use:

- Use Neo4j Aura role-based access controls.
- Store credentials in Key Vault or another secret manager.
- Add application-level write allowlists.
- Add lineage to the exact source query or report run.
- Add retention policies for investigation history.
- Add automated tests for graph write contracts.
- Add prompt and Cypher query guardrails.
- Separate demo, test, and production databases.
