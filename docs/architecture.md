# RCA Agent Architecture

This document describes the complete architecture for the Enterprise RCA Agent: the logical components, runtime flow, Azure services, data model, security boundaries, observability design, deployment topology, and key tradeoffs.

## Architecture Goals

The architecture is optimized for:

- Explainable business root cause analysis.
- Governed access to enterprise data in Azure Databricks.
- Separation between language-model reasoning and deterministic analytics.
- Secure handling of endpoints, secrets, workspace identifiers, and tenant information.
- Extensibility across data domains beyond AdventureWorks.
- A path from local demo to production deployment.

## Non-Goals

The architecture does not attempt to:

- Replace enterprise BI semantic governance.
- Prove statistical causality without business validation.
- Give agents unrestricted SQL access to all enterprise data.
- Store production secrets in the repository.
- Treat the model response as the system of record for calculations.

## Logical Architecture

```text
+--------------------------------------------------------------------------------+
|                                 Experience Layer                               |
|                                                                                |
|  Streamlit Apps          CLI Runners              Future API / Integration      |
|  app_simple.py           run_direct.py            FastAPI or platform service   |
|  app_clean.py            scripts/run_multi_agent.py                             |
+---------------------------------------+----------------------------------------+
                                        |
                                        v
+--------------------------------------------------------------------------------+
|                               Orchestration Layer                              |
|                                                                                |
|  Manual Orchestrator       Auto Discovery Orchestrator       REST Orchestrator  |
|  src/agent/*               src/agent/auto_discovery_*        src/agents/*       |
|                                                                                |
|  Responsibilities: intent parsing, workflow planning, phase control,            |
|  specialist routing, tool invocation, state management, report assembly.        |
+---------------------------------------+----------------------------------------+
                                        |
                                        v
+--------------------------------------------------------------------------------+
|                                  Agent Layer                                   |
|                                                                                |
|  Orchestrator | Data Retrieval | Hypothesis | RCA Analyst | Validator | Report |
|                                                                                |
|  Runs in Azure AI Foundry or through Azure AI compatible REST endpoints.        |
+------------------------+------------------------------+------------------------+
                         |                              |
                         v                              v
+------------------------------------+      +------------------------------------+
|             Tool Layer             |      |             Data Layer             |
|                                    |      |                                    |
|  Databricks SQL Tool                   |      |  Azure Databricks Lakehouse        |
|  Databricks SQL Tool            |      |  SQL Analytics Endpoint            |
|  Pareto Analyzer                   |      |  AdventureWorks Delta Tables       |
|  Contribution Analyzer             |      |  Gold RCA Views                    |
|  Anomaly Detector                  |      |  Future Enterprise Domains         |
+------------------+-----------------+      +------------------+-----------------+
                   |                                       |
                   v                                       v
+--------------------------------------------------------------------------------+
|                          Observability And Governance                          |
|                                                                                |
|  Structured logs, traces, metrics, Application Insights, Key Vault or secrets,  |
|  managed identity, least privilege access, query limits, audit trail.           |
+--------------------------------------------------------------------------------+
```

## Component Inventory

| Layer | Component | Files | Responsibility |
| --- | --- | --- | --- |
| Experience | Streamlit apps | `app.py`, `app_simple.py`, `app_clean.py`, `app_auto.py`, `app_copilot.py` | Interactive local user interfaces. |
| Experience | CLI runners | `run_direct.py`, `run_auto.py`, `run_simple.py`, `scripts/run_multi_agent.py` | Scriptable demos and investigation entry points. |
| Orchestration | Azure AI orchestration | `src/agent/orchestrator.py`, `src/agent/manual_orchestrator.py`, `src/agent/auto_discovery_orchestrator.py` | Coordinates specialist agents and phases. |
| Orchestration | REST-oriented orchestration | `src/agents/orchestrator.py`, `src/clients/azure_ai_client.py` | Lightweight API-key-compatible agent workflow. |
| Agent config | Prompt definitions | `config/prompts.yaml`, `config/multi_agent_prompts.yaml`, `src/agents/registry.py` | Defines roles, behavior, and system instructions. |
| Data access | Databricks SQL connector | `src/data/databricks_connector.py`, `src/tools/sql_query_tool.py` | Connects to Databricks SQL warehouse with Azure identity. |
| Data access | Databricks SQL | `src/tools/databricks_sql_tool.py` | Optional natural language SQL warehouse integration. |
| Analytics | Deterministic analysis | `src/analytics/*.py`, `src/tools/analysis_tool.py` | Pareto, contribution, and anomaly analysis. |
| Configuration | Runtime settings | `.env.example`, `.env.simple`, `src/config/settings.py` | Environment-driven configuration. |
| Observability | Logging and tracing | `src/agent/observability.py` | Investigation traces, metrics, and structured logging. |
| Documentation | Docs | `docs/*.md` | Business, architecture, deployment, and quickstart guidance. |

## Agent Architecture

The system is intentionally multi-agent because RCA is not a single task. It is a sequence of distinct cognitive and analytical steps.

| Agent | Input | Output | Why It Exists |
| --- | --- | --- | --- |
| Orchestrator | User question and optional context | Investigation plan and routed tasks | Keeps the workflow coherent and avoids ad hoc analysis. |
| Data Retrieval | Investigation plan and schema | Relevant facts and summaries | Separates data access from analysis reasoning. |
| Hypothesis Generator | Question plus retrieved context | Ranked testable hypotheses | Forces explicit possible causes before conclusions. |
| RCA Analyst | Data and hypotheses | Quantified findings | Applies deterministic statistics and impact calculations. |
| Validator | Findings, data summaries, assumptions | Quality checks and caveats | Reduces unsupported claims and weak reasoning. |
| Insight Synthesizer | Validated findings | Cross-cutting themes | Turns facts into business implications. |
| Report Generator | Findings, themes, caveats | Executive RCA report | Produces a clear, consumable business artifact. |

## Runtime Sequence

```text
1. User submits question
   Example: "Why did revenue decline in Q4 compared with Q3?"

2. Orchestrator extracts intent
   Metric: revenue
   Baseline: Q3
   Comparison: Q4
   Candidate dimensions: time, territory, product, customer

3. Data Retrieval prepares queries
   Tables: sales order header, sales order detail, product, territory, customer
   Measures: revenue, order count, units, average selling price, discount

4. Databricks returns governed data
   Results are summarized into structured JSON for downstream agents and tools.

5. Hypothesis Generator creates hypotheses
   Examples: territory mix shift, category volume decline, discount pressure.

6. RCA Analyst quantifies drivers
   Contribution analysis, Pareto analysis, anomaly checks, trend review.

7. Validator reviews evidence
   Checks sample size, missing dimensions, correlation versus causation, outliers.

8. Insight Synthesizer connects patterns
   Identifies broader business implications.

9. Report Generator produces answer
   Ranked root causes, evidence, caveats, and recommendations.
```

## Data Architecture

The recommended data foundation is a Databricks Lakehouse with three practical layers.

```text
Raw Files
  |
  v
Bronze or Raw Lakehouse Files
  |
  v
Silver Delta Tables
  Standardized names, types, keys, and ingestion metadata
  |
  v
Gold RCA Views
  Business-friendly joins and metrics for agent access
  |
  v
Databricks SQL Analytics Endpoint or Databricks SQL
  |
  v
RCA Agent Tools
```

### AdventureWorks Demonstration Model

The demonstration model should include:

- Sales order header for order-level date, customer, territory, subtotal, tax, freight, and total due.
- Sales order detail for line-level product, quantity, unit price, discount, and line total.
- Product, product category, and product subcategory dimensions.
- Customer dimension.
- Sales territory dimension.
- Date dimension for period comparisons.
- Gold view such as `adventureworks_sales_rca` for common RCA queries.

The business-case document includes an example notebook and SQL view: [BUSINESS_CASE.md](BUSINESS_CASE.md).

## Tool Architecture

Language models are used for planning, interpretation, and synthesis. Deterministic tools are used for calculations and data access.

| Tool | Purpose | Design Notes |
| --- | --- | --- |
| SQL query tool | Execute Databricks SQL queries and return JSON | Should be constrained with row limits and schema allowlists before production. |
| Databricks SQL tool | Natural language access to Databricks SQL | Useful for semantic model workflows, but requires capability validation. |
| Pareto analyzer | Find the vital few contributors | Deterministic and explainable. |
| Contribution analyzer | Quantify dimension-level impact | Useful for period-over-period variance. |
| Anomaly detector | Flag unusual values | Supports z-score, IQR, or related methods. |

## Configuration Architecture

Configuration is environment-driven. Committed files contain placeholders only.

| Variable Group | Examples | Purpose |
| --- | --- | --- |
| Azure AI | `AZURE_AI_ENDPOINT`, `AZURE_AI_API_KEY`, `AZURE_AI_MODEL_DEPLOYMENT` | Connect to Azure AI Foundry or AI Services. |
| Agent IDs | `AGENT_ORCHESTRATOR_ID`, `AGENT_RCA_ANALYST_ID` | Bind local orchestration to pre-created agents. |
| Databricks SQL | `DATABRICKS_SERVER_HOSTNAME`, `DATABRICKS_HTTP_PATH`, `DATABRICKS_CATALOG`, `DATABRICKS_SCHEMA`, `DATABRICKS_TABLE_PREFIX` | Query Lakehouse data through a SQL Warehouse. |
| Databricks identity | `DATABRICKS_TOKEN` | Authenticate Databricks SQL Warehouse requests. |
| Observability | `OBSERVABILITY_LOG_LEVEL`, `APPLICATIONINSIGHTS_CONNECTION_STRING` | Control logs and tracing exports. |
| RCA controls | `RCA_MAX_DIMENSIONS_TO_ANALYZE`, `RCA_PARETO_THRESHOLD` | Tune analysis behavior. |

## Security Architecture

### Secrets Boundary

Secrets must stay outside source control. The repository ignores `.env` and related local files. Production deployments should use Key Vault, Azure Container Apps secrets, GitHub Actions secrets, or managed identity.

### Data Boundary

The agent should query only approved Lakehouse tables or views. The recommended production posture is:

- Use gold views for analysis-ready surfaces.
- Restrict identity permissions to read-only access.
- Apply row-level security or workspace access controls where required.
- Avoid exposing raw sensitive columns to agent prompts.
- Add query allowlisting for production.

### Runtime Identity

Local development can use Azure CLI or service principal authentication. Production should prefer managed identity where the hosting environment and target services support it.

## Observability Architecture

The intended trace hierarchy is:

```text
Investigation Span
  |
  +-- Data Retrieval Phase
  |     +-- Databricks SQL Tool Call
  |     +-- SQL Warehouse Tool Call
  |
  +-- Hypothesis Generation Phase
  |
  +-- Analysis Phase
  |     +-- Pareto Tool Call
  |     +-- Contribution Tool Call
  |     +-- Anomaly Tool Call
  |
  +-- Validation Phase
  |
  +-- Synthesis Phase
  |
  +-- Report Generation Phase
```

Recommended metrics:

- Investigation count, success count, and failure count.
- End-to-end investigation duration.
- Duration by phase and agent.
- Tool call count, latency, and failure rate.
- Query row counts and guarded truncation counts.
- Token usage and estimated cost where available.
- User acceptance or report quality feedback.

## Deployment Architecture

### Local Development

```text
Developer Machine
  +-- Streamlit or CLI
  +-- .env local secrets
  +-- Azure CLI credential
  +-- Azure AI Foundry
  +-- Databricks SQL Endpoint
```

This is the fastest mode for prompt iteration and AdventureWorks validation.

### Azure Container Apps Production Pattern

```text
User
  |
  v
Azure Container Apps Ingress
  |
  v
RCA Agent App or API
  |
  +-- Managed Identity or secret references
  +-- Azure AI Foundry project
  +-- Azure Databricks SQL Endpoint
  +-- Application Insights
  +-- Key Vault or Container Apps secrets
```

Container Apps is a strong fit when the app needs HTTP ingress, managed scaling, secret references, and Azure identity integration.

### Azure Functions Pattern

Azure Functions can work for shorter, event-driven RCA workflows, but long-running multi-agent investigations can hit timeout and orchestration constraints. Durable Functions may be needed if workflows become longer or require checkpointing.

## Architecture Tradeoffs

| Decision | Benefit | Cost Or Risk | Mitigation |
| --- | --- | --- | --- |
| Multi-agent workflow | Clear specialization, easier validation, better traceability | More orchestration complexity and latency | Keep roles stable, add phase metrics, cache data summaries. |
| Deterministic analysis tools | Repeatable calculations and explainability | Requires tool maintenance and schema contracts | Keep analytics APIs small and test with fixtures. |
| Databricks Lakehouse first | Strong Microsoft data integration and governance | Requires Databricks permissions and SQL endpoint setup | Provide AdventureWorks setup and verification scripts. |
| Direct SQL support | Precise and auditable queries | Risk of broad or expensive queries | Add allowlists, row limits, query timeouts, and gold views. |
| Databricks SQL support | Natural language access to governed data | Behavior depends on semantic model quality | Treat as optional and validate outputs. |
| Environment configuration | Simple local setup | Local secret leakage risk | `.gitignore`, templates, secret scanning, production secret stores. |
| Streamlit demo apps | Fast demo loop | Multiple variants can confuse production path | Choose one primary app before production hardening. |

## Production Hardening Recommendations

1. Choose a single production entry point.
2. Add SQL allowlisting and schema-level guardrails.
3. Add typed input and output schemas for investigations and reports.
4. Add test fixtures for analytics calculations.
5. Add prompt regression tests for known AdventureWorks scenarios.
6. Add CI with unit tests, formatting checks, and secret scanning.
7. Use managed identity or Key Vault for production credentials.
8. Add Application Insights dashboards and alerts.
9. Implement report review and feedback capture.
10. Document supported metrics, dimensions, and caveats for each onboarded domain.

## Failure Modes And Controls

| Failure Mode | Example | Control |
| --- | --- | --- |
| Missing configuration | No Databricks endpoint or AI key | `verify_setup.py`, clear startup validation. |
| Permission error | Identity cannot read Lakehouse | Workspace access checklist and least-privilege role assignment. |
| Poor schema understanding | Agent queries wrong column | Schema registry, gold views, examples in prompts. |
| Expensive query | Broad table scan | Query timeout, row limit, TOP insertion, allowlisted views. |
| Unsupported conclusion | Model overstates causality | Validator role, caveats, confidence scoring. |
| Secret exposure | Local `.env` committed | `.gitignore`, secret scanning, Key Vault, rotation procedures. |

## Recommended Target State

The recommended production target is a single hosted RCA service running in Azure Container Apps, using managed identity where possible, querying approved Databricks gold views, calling Azure AI Foundry agents, emitting Application Insights telemetry, and producing typed RCA reports that business users can review and accept or reject.
