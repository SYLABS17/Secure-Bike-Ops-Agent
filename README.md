# Enterprise RCA Agent

An enterprise-grade Root Cause Analysis (RCA) agent that uses Azure AI Foundry, Azure Databricks, and governed analytics tooling to investigate business metric anomalies. The solution is designed to answer questions like: "Why did revenue drop last quarter?", "Which product categories explain the margin variance?", and "What customer or territory segments are driving the change?"

The project includes a Streamlit experience, multi-agent orchestration code, Databricks SQL and Databricks SQL integrations, statistical analysis tools, deployment guidance, and a complete AdventureWorks Lakehouse business case for demonstrating the solution safely before connecting production data.

## What This Repository Contains

This repository is a working implementation and reference architecture for an AI-assisted RCA workflow. It includes:

- A multi-agent RCA workflow built around Azure AI Foundry agents.
- Direct Azure AI REST client support for API-key-based agent orchestration.
- Databricks SQL warehouse tooling for governed Lakehouse queries.
- Optional Databricks SQL integration for natural language data access.
- Statistical analysis modules for Pareto, contribution, and anomaly analysis.
- Streamlit application entry points for local demos and interactive workflows.
- Environment templates with placeholders only, not live secrets.
- Documentation for architecture, business case, deployment, quickstart, and implementation approach.

## Core Business Problem

Business teams often know that a metric changed before they understand why. The investigation usually requires manual slicing across time, geography, product, customer, channel, and operational dimensions. Analysts then need to determine whether the change was driven by volume, price, mix, discounting, seasonality, data quality, or operational execution.

The RCA Agent compresses that cycle by using specialized agents and deterministic analytics tools to:

1. Interpret the business question.
2. Create a structured investigation plan.
3. Retrieve relevant data from Azure Databricks.
4. Generate hypotheses using RCA frameworks.
5. Quantify impact by dimension.
6. Validate findings and caveats.
7. Produce a concise report with recommendations.

## Primary Use Cases

- Revenue variance investigation.
- Margin erosion analysis.
- Product or SKU underperformance review.
- Sales territory performance analysis.
- Customer segment churn or retention RCA.
- Order volume, average order value, and discounting investigation.
- Executive business review preparation.
- Analyst productivity acceleration for recurring metric questions.

## Business Case And Demo Dataset

The first recommended demonstration uses AdventureWorks data loaded into a Azure Databricks Lakehouse. AdventureWorks is useful because it has sales orders, order details, products, categories, customers, and territories, which are enough to demonstrate realistic RCA scenarios without exposing production data.

Read the full business case, ROI model, and AdventureWorks Lakehouse setup plan in [docs/BUSINESS_CASE.md](docs/BUSINESS_CASE.md).

## End-To-End Business Use-Case Package

This repository now includes a complete E2E business use-case package that can be used for stakeholder demos, pilot planning, and production handoff:

- [docs/E2E_BUSINESS_USE_CASE.md](docs/E2E_BUSINESS_USE_CASE.md): the complete AdventureWorks revenue decline scenario from executive question to business action.
- [docs/DEMO_RUNBOOK.md](docs/DEMO_RUNBOOK.md): a facilitator runbook for a 30-45 minute business and technical demo.
- [docs/PILOT_AND_OPERATING_PLAN.md](docs/PILOT_AND_OPERATING_PLAN.md): pilot scope, operating model, support model, risks, and go/no-go criteria.
- [examples/adventureworks_revenue_decline_scenario.json](examples/adventureworks_revenue_decline_scenario.json): machine-readable scenario definition for demos and test harnesses.
- [examples/sample_rca_report.md](examples/sample_rca_report.md): sample executive RCA report format.

## Neo4j RCA DB Graph Package

The repository also includes a Neo4j graph database package named `RCA DB`. This package uses synthetic demo data to model the RCA investigation as connected business knowledge:

```text
Report -> Observation -> Driver -> Evidence -> Recommendation -> Action -> Owner
```

Use this path when the goal is graph explainability, RCA memory, owner accountability, or Neo4j Aura demos. Databricks remains the preferred layer for large-scale numeric aggregation; Neo4j stores the relationships behind the investigation.

- [docs/GRAPH_DB_RCA_DB.md](docs/GRAPH_DB_RCA_DB.md): graph model, schema, tradeoffs, and production hardening.
- [docs/GRAPH_DB_BUSINESS_CASE.md](docs/GRAPH_DB_BUSINESS_CASE.md): business case for the Neo4j RCA DB layer.
- [docs/GRAPH_DB_E2E_RUNBOOK.md](docs/GRAPH_DB_E2E_RUNBOOK.md): end-to-end Neo4j Aura demo runbook.
- [graph/neo4j/README.md](graph/neo4j/README.md): setup instructions for the graph package.
- [graph/neo4j/schema.cypher](graph/neo4j/schema.cypher): Neo4j constraints and indexes.
- [graph/neo4j/seed_synthetic_rca_db.cypher](graph/neo4j/seed_synthetic_rca_db.cypher): synthetic RCA DB graph data.
- [graph/neo4j/rca_db_queries.cypher](graph/neo4j/rca_db_queries.cypher): saved Cypher query pack.

## High-Level Architecture

```text
User or Business Analyst
        |
        v
Streamlit UI / Script / API Entry Point
        |
        v
RCA Orchestration Layer
        |
        +--> Azure AI Foundry Agents
        |       +--> Orchestrator
        |       +--> Data Retrieval
        |       +--> Hypothesis Generator
        |       +--> RCA Analyst
        |       +--> Validator
        |       +--> Insight Synthesizer
        |       +--> Report Generator
        |
        +--> Tool Layer
        |       +--> Databricks SQL Query Tool
        |       +--> Databricks SQL Tool
        |       +--> Pareto Analysis
        |       +--> Contribution Analysis
        |       +--> Anomaly Detection
        |
        v
Azure Databricks Lakehouse / SQL Analytics Endpoint
        |
        v
AdventureWorks or Enterprise Curated Tables
```

The complete architecture, components, runtime flows, security boundaries, and deployment topology are documented in [docs/architecture.md](docs/architecture.md). The methodology and design tradeoffs are documented in [docs/approach.md](docs/approach.md).

## Repository Structure

```text
rca-agent/
|-- app.py                         Main Streamlit app variant
|-- app_auto.py                    Auto-discovery Streamlit app variant
|-- app_clean.py                   Clean Streamlit app variant
|-- app_copilot.py                 Copilot-oriented app variant
|-- app_simple.py                  Minimal app variant
|-- run_auto.py                    Auto-discovery runner
|-- run_direct.py                  Direct Azure AI runner
|-- run_simple.py                  Minimal runner
|-- requirements.txt               Python dependencies
|-- requirements-neo4j.txt         Optional Neo4j loader dependency
|-- .env.example                   Full placeholder configuration template
|-- .env.simple                    Minimal placeholder configuration template
|-- config/
|   |-- prompts.yaml               Single-agent prompt configuration
|   |-- multi_agent_prompts.yaml   Multi-agent prompt configuration
|   |-- schema.yaml                Data schema metadata
|   |-- settings.py                Legacy or root-level settings module
|-- docs/
|   |-- architecture.md            Complete architecture and component design
|   |-- approach.md                RCA methodology, decisions, and tradeoffs
|   |-- BUSINESS_CASE.md           Business case and AdventureWorks Lakehouse plan
|   |-- E2E_BUSINESS_USE_CASE.md   End-to-end business scenario and workflow
|   |-- DEMO_RUNBOOK.md            Facilitator script for stakeholder demos
|   |-- PILOT_AND_OPERATING_PLAN.md Pilot, operating, support, and risk plan
|   |-- GRAPH_DB_RCA_DB.md         Neo4j RCA DB graph model and architecture
|   |-- GRAPH_DB_BUSINESS_CASE.md  Business case for graph-backed RCA
|   |-- GRAPH_DB_E2E_RUNBOOK.md    Neo4j Aura E2E demo runbook
|   |-- DEPLOYMENT.md              Deployment guide
|   |-- QUICKSTART.md              Quickstart guide
|-- examples/
|   |-- adventureworks_revenue_decline_scenario.json
|   |-- rca_db_graph_scenario.json
|   |-- sample_rca_report.md
|-- graph/
|   |-- neo4j/
|       |-- README.md
|       |-- schema.cypher
|       |-- seed_synthetic_rca_db.cypher
|       |-- rca_db_queries.cypher
|       |-- aura_saved_queries.py
|       |-- load_rca_db.py
|-- scripts/
|   |-- diagnose_auth.py           Azure AI authentication diagnostics
|   |-- setup_agents_api.py        Azure AI agent creation via REST API
|   |-- validate_agents.py         Agent validation utility
|   |-- verify_setup.py            Environment and Databricks verification utility
|   |-- run_multi_agent.py         CLI runner for multi-agent investigations
|-- src/
|   |-- agent/                     Foundry agent orchestration implementations
|   |-- agents/                    Lightweight REST-oriented agent orchestration
|   |-- analytics/                 Deterministic analysis methods
|   |-- clients/                   Azure AI REST client
|   |-- config/                    Runtime settings models
|   |-- data/                      Databricks connector, schema registry, query builder
|   |-- integrations/              Deep research, Grafiti, SharePoint integration stubs
|   |-- tools/                     SQL, Databricks SQL, and analysis tools
|   |-- utils/                     Shared utilities
|-- tests/
    |-- test_integrations_e2e.py   Integration test scaffold
```

## Main Components

### Azure AI Foundry Agents

The agent architecture separates responsibilities across specialized roles:

| Agent | Responsibility |
| --- | --- |
| Orchestrator | Parses the user question, plans the investigation, coordinates specialists, and manages the final answer flow. |
| Data Retrieval | Determines which data is required and retrieves it through Databricks SQL or Databricks SQL. |
| Hypothesis Generator | Generates testable hypotheses using structured RCA patterns such as 5 Whys, fishbone, and mix-volume-rate decomposition. |
| RCA Analyst | Applies quantitative methods to test hypotheses and rank drivers by impact. |
| Validator | Checks data quality, reasoning quality, sample size, caveats, and unsupported claims. |
| Insight Synthesizer | Connects findings across dimensions and identifies strategic implications. |
| Report Generator | Produces an executive-ready summary with evidence, ranked root causes, confidence, and recommendations. |

### Azure Databricks Data Layer

The recommended data layer is a Databricks Lakehouse with a SQL analytics endpoint. The demo uses AdventureWorks tables, but the same architecture can support production domains such as sales, support, finance, supply chain, marketing, or operations.

Core data patterns:

- Bronze or raw files land in Databricks Lakehouse files.
- Silver Delta tables standardize column names, types, and keys.
- Gold views expose analyst-friendly RCA surfaces.
- SQL endpoint provides governed T-SQL access.
- Databricks SQL can provide natural language query support where available.

### Analytics Tool Layer

The agent should not rely on language-model reasoning for every calculation. Deterministic tools handle quantitative work:

- [src/analytics/pareto.py](src/analytics/pareto.py): identifies the vital few contributors.
- [src/analytics/contribution.py](src/analytics/contribution.py): quantifies baseline-to-comparison changes by dimension.
- [src/analytics/anomaly.py](src/analytics/anomaly.py): flags unusual values using statistical methods.
- [src/tools/sql_query_tool.py](src/tools/sql_query_tool.py): runs governed Databricks SQL queries and returns structured JSON.
- [src/tools/databricks_sql_tool.py](src/tools/databricks_sql_tool.py): calls Databricks SQL when configured.

## End-To-End Investigation Flow

1. A user asks a business question, such as "Why did revenue decline in Q4?"
2. The orchestration layer extracts metric, time periods, relevant dimensions, and ambiguity.
3. The data retrieval role identifies required tables and queries.
4. Databricks SQL or Databricks SQL retrieves the relevant facts and dimensional breakdowns.
5. The hypothesis generator proposes likely drivers such as volume decline, product mix shift, discounting, territory weakness, seasonality, or customer attrition.
6. The RCA analyst applies contribution, Pareto, and anomaly analysis to quantify drivers.
7. The validator checks whether evidence supports the claims.
8. The insight synthesizer connects patterns across analyses.
9. The report generator produces the final RCA narrative and recommendations.

## RCA DB Graph Investigation Flow

For the Neo4j path, the RCA outcome can be stored and explored as a graph:

1. Create constraints and indexes from [graph/neo4j/schema.cypher](graph/neo4j/schema.cypher).
2. Load the synthetic RCA DB graph from [graph/neo4j/seed_synthetic_rca_db.cypher](graph/neo4j/seed_synthetic_rca_db.cypher).
3. Explore the investigation with [graph/neo4j/rca_db_queries.cypher](graph/neo4j/rca_db_queries.cypher).
4. Trace the executive report to observations, drivers, evidence, recommendations, actions, and owners.
5. Use the graph model as the production target for RCA memory after governance review.

## Quick Start

### Prerequisites

- Windows, macOS, or Linux with Python 3.10 or later.
- Azure subscription with access to Azure AI Foundry or Azure AI Services.
- Azure Databricks workspace and Lakehouse for data-backed investigations.
- Azure CLI authenticated with `az login` for identity-based flows.
- Databricks SQL connector if using direct Databricks SQL access.

### Clone And Set Up

```bash
git clone https://github.com/SYLABS17/RCA-Agent.git
cd RCA-Agent
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

macOS or Linux:

```bash
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Fill in `.env` locally. Do not commit it.

### Minimum Azure AI Configuration

```env
AZURE_AI_ENDPOINT=https://<your-ai-resource>.services.ai.azure.com/api/projects/<your-project>
AZURE_AI_API_KEY=<your-azure-ai-api-key>
AZURE_AI_MODEL_DEPLOYMENT=gpt-4o
```

Alternative connection string style:

```env
AZURE_AI_PROJECT_CONNECTION_STRING=https://<region>.api.azureml.ms;<subscription-id>;<resource-group>;<project-name>
```

### Minimum Databricks Configuration

```env
DATABRICKS_SERVER_HOSTNAME=<your-workspace-host>.azuredatabricks.net
DATABRICKS_HTTP_PATH=/sql/1.0/warehouses/<warehouse-id>
DATABRICKS_TOKEN=<your-databricks-token>
DATABRICKS_CATALOG=main
DATABRICKS_SCHEMA=rca_demo
DATABRICKS_TABLE_PREFIX=adventureworks_
```

For production, prefer managed identity or a secret store rather than local secrets.

## Running The Application

### Simple Streamlit App

```bash
streamlit run app_simple.py
```

### Clean Streamlit App

```bash
streamlit run app_clean.py
```

### Auto-Discovery App

```bash
streamlit run app_auto.py
```

### Direct Runner

```bash
python run_direct.py
```

### Multi-Agent CLI Runner

```bash
python scripts/run_multi_agent.py "Why did revenue decline quarter over quarter?"
```

## Agent Setup And Validation

List existing agents:

```bash
python scripts/setup_agents_api.py --list
```

Create missing agents:

```bash
python scripts/setup_agents_api.py --create
```

Validate agent configuration:

```bash
python scripts/validate_agents.py --verbose
```

Verify local setup and Databricks connectivity:

```bash
python scripts/verify_setup.py
```

Diagnose Azure AI authentication:

```bash
python scripts/diagnose_auth.py
```

## AdventureWorks Lakehouse Setup Summary

1. Create a Databricks Lakehouse named `RCAAdventureWorksLH`.
2. Upload AdventureWorks source files into `Files/adventureworks/raw`.
3. Use a Databricks notebook to normalize columns and write Delta tables.
4. Create a gold view such as `adventureworks_sales_rca`.
5. Configure `.env` with the Databricks SQL warehouse and Lakehouse name.
6. Grant the runtime identity read access to the workspace and Lakehouse.
7. Test queries through [src/tools/sql_query_tool.py](src/tools/sql_query_tool.py).

The full table list, notebook example, and SQL view are in [docs/BUSINESS_CASE.md](docs/BUSINESS_CASE.md).

## Example Questions

- Why did total revenue decline quarter over quarter?
- Which territories contributed most to the revenue gap?
- Was the variance driven by units, price, discounting, or product mix?
- Which product categories explain 80 percent of the decline?
- Are there anomalous customers or orders affecting the result?
- Which recommendations should sales operations act on first?

For a fully packaged scenario with audience, workflow, data requirements, success metrics, and human approval points, see [docs/E2E_BUSINESS_USE_CASE.md](docs/E2E_BUSINESS_USE_CASE.md).

For the Neo4j graph-database version of the scenario, see [docs/GRAPH_DB_RCA_DB.md](docs/GRAPH_DB_RCA_DB.md) and [docs/GRAPH_DB_E2E_RUNBOOK.md](docs/GRAPH_DB_E2E_RUNBOOK.md).

## Expected Output

The desired report shape is:

- Executive summary with the bottom-line answer.
- Ranked root causes by contribution to the variance.
- Supporting evidence and query-backed metrics.
- Confidence assessment and caveats.
- Immediate actions, short-term actions, and follow-up analysis.
- Suggested owners and measurement plan.

## Security Model

Security principles:

- Never commit `.env`, `.env.local`, keys, tokens, tenant IDs, server hostnames, or endpoint-specific secrets.
- Keep committed configuration files as placeholders only.
- Store production secrets in Azure Key Vault, Azure Container Apps secrets, GitHub Actions secrets, or another approved secret store.
- Prefer managed identity for Azure-hosted workloads where supported.
- Give the runtime identity the minimum read permissions required for the Lakehouse.
- Do not log full access tokens, API keys, connection strings, or raw sensitive rows.
- Rotate any secret that was ever stored in a local file before publishing.

The repository includes [.gitignore](.gitignore) rules for environment files, Python caches, virtual environments, logs, and build artifacts.

## Observability

The codebase includes an observability layer in [src/agent/observability.py](src/agent/observability.py). The intended telemetry model includes:

- Investigation-level traces.
- Phase-level traces for data retrieval, hypothesis generation, analysis, validation, synthesis, and report generation.
- Agent task duration metrics.
- Tool execution metrics.
- Error counters and failure diagnostics.
- Optional Azure Monitor and Application Insights export.

## Deployment Options

Recommended deployment options:

| Option | Best For | Notes |
| --- | --- | --- |
| Local Streamlit | Demo and development | Fastest path to validate prompts and data access. |
| Azure Container Apps | Production API or app hosting | Good fit for managed identity, secrets, scaling, and ingress. |
| Azure Functions | Event-driven or lightweight API | Useful when workflows are short and stateless. |
| Internal platform service | Enterprise integration | Best when integrating with existing identity, observability, and CI/CD. |

Deployment details are in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Testing And Quality

Current validation utilities focus on configuration and integration readiness. Before production use, add tests for:

- Query builder correctness.
- SQL safety and allowlisted schemas.
- Analytics calculations on known fixtures.
- Agent prompt regression scenarios.
- Databricks connector error handling.
- Report schema and output validation.
- Secret scanning in CI.

## Known Constraints

- Databricks SQL access requires correct workspace permissions and ODBC setup for direct SQL flows.
- Agent quality depends on prompt quality, available data, and schema clarity.
- RCA findings are decision support, not automatic proof of causality.
- Strong production use should include approved semantic models, query guardrails, and human review.
- The current repository contains multiple app variants from development; choose a primary entry point before production hardening.

## Documentation Map

- [docs/architecture.md](docs/architecture.md): complete architecture and component design.
- [docs/approach.md](docs/approach.md): implementation approach, RCA methodology, and architecture tradeoffs.
- [docs/BUSINESS_CASE.md](docs/BUSINESS_CASE.md): business case, ROI model, and AdventureWorks Lakehouse plan.
- [docs/E2E_BUSINESS_USE_CASE.md](docs/E2E_BUSINESS_USE_CASE.md): complete end-to-end business use case.
- [docs/DEMO_RUNBOOK.md](docs/DEMO_RUNBOOK.md): stakeholder demo runbook.
- [docs/PILOT_AND_OPERATING_PLAN.md](docs/PILOT_AND_OPERATING_PLAN.md): pilot and operating model.
- [docs/GRAPH_DB_RCA_DB.md](docs/GRAPH_DB_RCA_DB.md): Neo4j RCA DB graph model and architecture.
- [docs/GRAPH_DB_BUSINESS_CASE.md](docs/GRAPH_DB_BUSINESS_CASE.md): business case for graph-backed RCA.
- [docs/GRAPH_DB_E2E_RUNBOOK.md](docs/GRAPH_DB_E2E_RUNBOOK.md): Neo4j Aura demo runbook.
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md): deployment and Azure setup guidance.
- [docs/QUICKSTART.md](docs/QUICKSTART.md): quickstart workflow.
- [examples/adventureworks_revenue_decline_scenario.json](examples/adventureworks_revenue_decline_scenario.json): machine-readable scenario definition.
- [examples/rca_db_graph_scenario.json](examples/rca_db_graph_scenario.json): machine-readable Neo4j RCA DB scenario definition.
- [examples/sample_rca_report.md](examples/sample_rca_report.md): sample executive RCA output.
- [graph/neo4j/README.md](graph/neo4j/README.md): Neo4j graph setup instructions.
- [QUICKSTART_SIMPLE.md](QUICKSTART_SIMPLE.md): minimal setup path.
- [QUICKSTART_COPILOT.md](QUICKSTART_COPILOT.md): Copilot-oriented quickstart.
- [REPLICATION_GUIDE.md](REPLICATION_GUIDE.md): replication guide for rebuilding the system.

## Recommended Production Hardening Backlog

1. Pick one app entry point and remove or archive older variants.
2. Add CI with linting, unit tests, and secret scanning.
3. Add a typed report schema for agent outputs.
4. Add SQL allowlisting and query cost controls.
5. Add prompt regression tests using fixed AdventureWorks scenarios.
6. Move production secrets to managed secret infrastructure.
7. Add deployment IaC for the selected hosting model.
8. Add dashboards for latency, errors, cost, query volume, and report acceptance.

## License

No license file is currently included. Add an approved license before distributing outside the intended organization or audience.
