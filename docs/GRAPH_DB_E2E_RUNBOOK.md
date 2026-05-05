# RCA DB End-To-End Demo Runbook

## Objective

Demonstrate how `RCA DB` uses Neo4j to represent a complete root-cause investigation as a connected business graph.

The demo should prove that RCA is not only a generated answer. It is a traceable network of metric observations, drivers, evidence, recommendations, owners, actions, agents, and data sources.

## Audience

- Business executives.
- Sales, finance, product, or operations leaders.
- Data analytics teams.
- Platform and architecture teams.
- AI agent stakeholders.

## Demo Prerequisites

- Neo4j Aura instance, Neo4j Desktop database, or another Neo4j 5.x database.
- Access to Neo4j Browser, Aura Explorer, or `cypher-shell`.
- Local clone of this repository.
- No production credentials or sensitive data required.

## Setup Steps

1. Open Neo4j Aura Explorer or Neo4j Browser.
2. Run [graph/neo4j/schema.cypher](../graph/neo4j/schema.cypher).
3. Run [graph/neo4j/seed_synthetic_rca_db.cypher](../graph/neo4j/seed_synthetic_rca_db.cypher).
4. Open [graph/neo4j/rca_db_queries.cypher](../graph/neo4j/rca_db_queries.cypher).
5. Save the queries you want to show during the demo.
6. Start with the `Executive root cause chain` query.

Optional Python load:

```powershell
pip install -r requirements-neo4j.txt
$env:NEO4J_URI = "neo4j+s://<your-aura-host>"
$env:NEO4J_USERNAME = "neo4j"
$env:NEO4J_PASSWORD = "<your-password>"
python graph\neo4j\load_rca_db.py
```

## Demo Flow

### 1. Open With The Business Question

Use this prompt as the story anchor:

```text
Why did revenue decline in FY2025 Q4 compared with FY2025 Q3, and what should the business do next?
```

Explain that the graph stores the investigation outcome and the reasoning path behind it.

### 2. Show The Full Graph

Run query `1. Full RCA DB graph`.

Talk track:

- The graph is synthetic and safe for demo.
- It shows the investigation as connected business knowledge.
- The goal is not just visualization; the goal is traceability.

### 3. Show Root Cause Traceability

Run query `2. Executive root cause chain`.

Talk track:

- Each driver connects to the revenue decline observation.
- Each driver can have evidence and recommendations.
- Executives can see why the agent made a recommendation.

### 4. Show Ranked Drivers

Run query `3. Ranked drivers by impact`.

Talk track:

- The graph stores impact and confidence on the relationship between driver and observation.
- Ranking is explicit and queryable.
- Business users can challenge or validate each driver.

### 5. Show Evidence

Run query `4. Evidence by driver`.

Talk track:

- Evidence is attached to the driver it supports.
- Evidence can come from Databricks, SQL, files, analyst notes, or approved agent outputs.
- Production deployments should retain source query lineage.

### 6. Show Recommendations And Owners

Run query `5. Recommendations and owners`.

Talk track:

- RCA must end with action.
- Recommendations are linked to drivers and owners.
- Follow-up actions make the RCA operational.

### 7. Show Report-To-Action Path

Run query `8. Report to action traceability`.

Talk track:

- This is the business accountability path.
- A report is not a dead document; it connects to action and ownership.
- This is where Neo4j adds value beyond a static markdown report.

## Expected Demo Outcome

By the end of the demo, stakeholders should understand:

- Why Neo4j is useful for RCA explainability.
- How synthetic data demonstrates the graph model safely.
- How the graph links observations, drivers, evidence, and actions.
- How this can become an RCA memory layer for future investigations.
- What must be integrated before production use.

## Common Questions

| Question | Suggested Answer |
| --- | --- |
| Is this production data? | No. It is synthetic demo data designed to show the RCA graph model safely. |
| Does Neo4j replace Databricks? | No. Databricks remains the right place for large-scale aggregation. Neo4j stores relationships, evidence, traceability, and RCA memory. |
| Can the agent write to this graph? | Yes, with a controlled write API and allowlisted Cypher patterns. |
| Can we use real business data? | Yes, after security, schema mapping, and governance review. |
| Why not keep this in a report? | Reports are static. A graph lets teams query evidence, owners, similar incidents, and action history. |

## Follow-Up Actions

- Pick one real recurring RCA process.
- Map its metric, dimensions, evidence, recommendations, and owners to the graph model.
- Decide whether Neo4j will store only RCA outcomes or also intermediate agent reasoning artifacts.
- Define who can write, approve, and delete RCA graph records.
- Add production telemetry and backup policies.
