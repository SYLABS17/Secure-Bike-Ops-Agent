# RCA DB Neo4j Graph Package

This folder contains a complete synthetic Neo4j graph package for the RCA Agent business use case. It creates an `RCA DB` demo graph for a revenue decline investigation, including metrics, periods, observations, drivers, evidence, recommendations, actions, owners, agents, reports, and data lineage.

The graph is synthetic and safe to publish. It is designed for Neo4j Aura, Neo4j Desktop, Neo4j Browser, or `cypher-shell`.

## Files

| File | Purpose |
| --- | --- |
| `schema.cypher` | Constraints and indexes for the RCA DB graph model |
| `seed_synthetic_rca_db.cypher` | Synthetic E2E RCA graph data |
| `rca_db_queries.cypher` | Saved query pack for demos and exploration |
| `aura_saved_queries.py` | Python helper that prints Aura Explorer saved queries |
| `load_rca_db.py` | Optional Python loader for Neo4j Aura or another Neo4j endpoint |

## Quick Start In Neo4j Aura

1. Create or open a Neo4j Aura instance.
2. Open Query in Aura Explorer.
3. Run `schema.cypher`.
4. Run `seed_synthetic_rca_db.cypher`.
5. Save selected queries from `rca_db_queries.cypher` or `aura_saved_queries.py`.
6. Start with the query named `Executive root cause chain`.

## Quick Start With Python

Install the optional Neo4j driver:

```powershell
pip install -r requirements-neo4j.txt
```

Set connection variables:

```powershell
$env:NEO4J_URI = "neo4j+s://<your-aura-host>"
$env:NEO4J_USERNAME = "neo4j"
$env:NEO4J_PASSWORD = "<your-password>"
$env:NEO4J_DATABASE = "neo4j"
python graph\neo4j\load_rca_db.py
```

Do not commit real Neo4j credentials. Keep credentials in local environment variables, a local `.env` file ignored by git, or a secret manager.

## Demo Story

The graph models this business question:

```text
Why did revenue decline in FY2025 Q4 compared with FY2025 Q3, and which drivers should the business act on first?
```

The expected executive answer is traceable through graph relationships:

```text
Report -> Observation -> Driver -> Evidence -> Recommendation -> Action -> Owner
```

This lets a demo audience inspect not just the answer, but also the evidence, ownership, and action path behind the answer.
