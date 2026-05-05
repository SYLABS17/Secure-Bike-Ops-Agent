# RCA Agent Approach And Architecture Tradeoffs

This document explains the implementation approach, root cause analysis methodology, major design decisions, tradeoffs, and recommended path from demonstration to production.

## Product Approach

The RCA Agent is designed as a decision-support system for business analysis. It does not simply chat over data. It follows a structured investigation workflow that combines language-model planning with deterministic analytics.

The approach has five principles:

1. Make the business question explicit.
2. Generate hypotheses before drawing conclusions.
3. Query governed data, not screenshots or untrusted exports.
4. Use deterministic tools for calculations.
5. Communicate findings with evidence, confidence, and caveats.

## RCA Methodology

The investigation process follows this pattern:

```text
Question
  -> Problem Definition
  -> Metric and Period Identification
  -> Hypothesis Generation
  -> Data Retrieval
  -> Quantitative Analysis
  -> Validation
  -> Insight Synthesis
  -> Recommendations
  -> Follow-up Measurement Plan
```

## Detailed RCA Steps

### 1. Problem Definition

The system identifies the metric, direction of change, baseline period, comparison period, dimensions, and user intent. If the user asks a vague question, the agent should either infer safe defaults or ask for clarification.

Examples:

- Metric: revenue, margin, order count, customer count, churn, average selling price.
- Baseline: prior quarter, prior month, same period last year, forecast.
- Comparison: current quarter, current month, actuals.
- Dimensions: territory, product category, subcategory, customer, channel, salesperson, date.

### 2. Hypothesis Generation

The agent generates testable hypotheses before analysis. This reduces hindsight bias and keeps the investigation transparent.

Common hypothesis families:

- Volume: fewer orders, fewer customers, fewer units.
- Rate: lower price, heavier discounting, lower margin rate.
- Mix: shift toward lower-value products, customers, territories, or channels.
- Timing: seasonality, delayed shipments, calendar effects.
- Operational: fulfillment, inventory, capacity, process delays.
- Data quality: missing records, late-arriving data, schema changes.
- External: competitive, market, macroeconomic, or policy effects.

### 3. Data Retrieval

The system retrieves only data needed for the investigation. The preferred production pattern is querying approved Databricks gold views rather than raw tables.

Data retrieval should return:

- Overall baseline and comparison totals.
- Breakdown by relevant dimensions.
- Row counts and date ranges.
- Any missing data or quality caveats.
- Query metadata where safe to log.

### 4. Quantitative Analysis

The RCA Analyst uses deterministic methods where possible:

- Contribution analysis to quantify each dimension's share of total change.
- Pareto analysis to identify the small set of drivers that explain most of the variance.
- Anomaly detection to flag unusually high or low values.
- Trend review to distinguish one-time spikes from persistent shifts.

### 5. Validation

The Validator checks whether the evidence supports the conclusion. This step is especially important because language models can produce plausible but unsupported explanations.

Validation questions:

- Is the sample size large enough?
- Are baseline and comparison periods comparable?
- Are there missing records or late-arriving data?
- Is the conclusion causal or only correlational?
- Are there alternative explanations still untested?
- Did the query use the right grain and joins?

### 6. Synthesis And Reporting

The final report should be concise but evidence-backed:

- Bottom-line answer.
- Ranked root causes.
- Quantified contribution by driver.
- Confidence and caveats.
- Recommended actions.
- Owners and follow-up measures.

## Why Multi-Agent Instead Of Single-Agent

| Dimension | Single Agent | Multi-Agent |
| --- | --- | --- |
| Reasoning quality | One broad prompt handles everything | Roles focus on specific cognitive tasks. |
| Debuggability | Hard to know where failure occurred | Failures map to data, hypothesis, analysis, validation, or reporting phase. |
| Prompt size | Large prompt accumulates every instruction | Smaller role prompts are easier to tune. |
| Governance | Less separation of duties | Validator and report roles create quality gates. |
| Latency | Potentially lower | Potentially higher because phases are sequential. |
| Production control | Simpler runtime | Better observability and traceability. |

Decision: use multi-agent orchestration for this use case because RCA is a multi-step reasoning and evidence workflow. The additional complexity is justified by traceability, quality checks, and clearer ownership of each phase.

## Why Deterministic Tools Instead Of Model-Only Analysis

Language models are useful for interpretation and synthesis, but calculations must be repeatable. The architecture therefore keeps calculations in Python tools.

Benefits:

- Repeatable outputs.
- Easier testing.
- Clear formulas.
- Better auditability.
- Less risk of arithmetic mistakes.

Tradeoff:

- Tools require schema contracts and maintenance.
- New analysis types must be implemented deliberately.

Decision: use models to choose and explain analyses, not to invent the numeric results.

## Why Azure Databricks Lakehouse

Databricks Lakehouse provides a practical path for governed analytics data:

- Delta tables for curated data.
- SQL analytics endpoint for T-SQL access.
- Integration with Power BI and Databricks workloads.
- Workspace-level governance.
- Optional Databricks SQL integration.

Tradeoffs:

- Requires Databricks workspace capacity and workspace permissions.
- Direct SQL access needs ODBC and identity setup.
- Semantic quality depends on how the Lakehouse and views are modeled.

Decision: use Databricks as the primary analytical data plane, with AdventureWorks as the first safe demo domain.

## Why AdventureWorks First

AdventureWorks is a strong demonstration dataset because it includes realistic sales dimensions without production sensitivity:

- Sales orders and line items.
- Products, categories, and subcategories.
- Customers.
- Sales territories.
- Dates and revenue-like measures.

It supports realistic RCA questions about revenue, product mix, territory performance, order volume, average selling price, and discounts.

Tradeoff:

- AdventureWorks is simpler than real enterprise data.
- It may not include every operational driver, such as inventory or campaign history.

Decision: use AdventureWorks for demonstration and regression testing, then onboard one real business domain after the workflow is trusted.

## Why Direct SQL And Databricks SQL Both Exist

The repository supports both direct SQL and Databricks SQL-style access because they serve different needs.

| Access Pattern | Strength | Risk | Best Use |
| --- | --- | --- | --- |
| Direct SQL endpoint | Precise, auditable, testable | Requires query control and SQL safety | Production analytics over approved views. |
| Databricks SQL | Natural language semantic access | Depends on semantic model quality | User-friendly exploration and governed semantic domains. |

Decision: keep both. Use direct SQL for critical quantified analysis and Databricks SQL where semantic governance is strong.

## Query Safety Approach

The current code includes row limits and timeout patterns, but production should add stricter controls.

Recommended controls:

- Query only approved gold views.
- Add schema allowlists.
- Block write, update, delete, merge, drop, and administrative commands.
- Add maximum row counts.
- Add maximum query duration.
- Log query shape and result metadata.
- Avoid logging raw sensitive rows.

## Prompt Approach

Prompts are stored in configuration files so roles can be tuned without rewriting orchestration code.

Recommended prompt design:

- Keep each role focused.
- Require evidence and uncertainty.
- Make tools the source of quantitative truth.
- Ask agents to state assumptions.
- Keep report style consistent.
- Include schema examples for each data domain.

## Configuration Approach

Use `.env.example` and `.env.simple` as templates only. Runtime values should come from local `.env` during development and managed secret systems in production.

Recommended hierarchy:

1. Local development: `.env` ignored by git.
2. Shared dev environment: Azure Key Vault or platform secret store.
3. Production: managed identity plus Key Vault or container secret references.
4. CI/CD: GitHub Actions secrets or OIDC to Azure, never committed files.

## Security Approach

The security posture is built around least privilege and no committed secrets.

Controls:

- `.env` ignored by git.
- Placeholder-only templates.
- Secret rotation if a key was ever exposed locally.
- Read-only Databricks identity.
- Managed identity where possible.
- Sanitized logging.
- Human review before acting on RCA recommendations.

## Observability Approach

The system should be observable at the investigation, phase, agent, and tool levels.

What to measure:

- Investigation duration.
- Agent phase duration.
- Tool latency.
- Query failures.
- Prompt or model failures.
- Report generation failures.
- Cost and token usage.
- User feedback on report usefulness.

Why this matters:

- RCA workflows can be long-running.
- Failures need to be attributable to a phase.
- Cost can grow with repeated agent calls.
- Business trust depends on explainability and consistency.

## Deployment Approach

### Demo Phase

Use local Streamlit with AdventureWorks in Databricks.

Goal:

- Prove end-to-end data access.
- Tune prompts.
- Validate expected RCA output.
- Capture stakeholder feedback.

### Pilot Phase

Use one real domain with approved gold views.

Goal:

- Validate real business utility.
- Add query guardrails.
- Add observability.
- Test identity and access model.

### Production Phase

Host the app or API in Azure Container Apps or an approved internal platform.

Goal:

- Use managed secrets and identity.
- Add CI/CD.
- Add monitoring and alerting.
- Add support process and report quality review.

## Key Architecture Tradeoffs

### Multi-Agent Latency Versus Quality

Multi-agent workflows can take longer because tasks happen in phases. The benefit is higher quality, better validation, and clearer auditability.

Mitigation:

- Cache schema and common query results.
- Parallelize independent analysis where appropriate.
- Keep agent prompts concise.
- Use deterministic tools for repeated calculations.

### Flexibility Versus Control

Agents can explore many paths, but production systems need predictable boundaries.

Mitigation:

- Use approved views.
- Limit tool permissions.
- Add query allowlists.
- Use report schemas.
- Require confidence and caveats.

### Natural Language Access Versus SQL Precision

Natural language data access is ergonomic, but precise SQL is easier to audit.

Mitigation:

- Use natural language for exploration.
- Use direct SQL for final quantified claims.
- Log generated SQL or query summaries where available.

### Local Demo Speed Versus Production Readiness

Streamlit apps are excellent for iteration, but production services need identity, scaling, monitoring, and deployment automation.

Mitigation:

- Use Streamlit for demos.
- Package a single API or app for production.
- Add IaC and CI/CD after the pilot stabilizes.

## Recommended Implementation Roadmap

| Phase | Outcome | Exit Criteria |
| --- | --- | --- |
| 1. Documentation and security baseline | Public-safe repository | No live secrets, comprehensive docs, private repo ready. |
| 2. AdventureWorks Lakehouse | Demo data model | Tables loaded, gold view created, SQL endpoint tested. |
| 3. Agent setup | Working AI workflow | Agents created, prompts loaded, sample questions complete. |
| 4. Analytics validation | Trusted calculations | Pareto, contribution, and anomaly tests pass on known fixtures. |
| 5. Pilot domain | Business value proof | One real metric family onboarded and accepted by stakeholders. |
| 6. Production hardening | Operable service | CI/CD, monitoring, secrets, guardrails, and support model in place. |

## Acceptance Criteria For A Complete RCA

A report is complete only when it includes:

- The question restated in business terms.
- Metric, baseline, comparison, and filters.
- Data sources used.
- Ranked root causes with quantified impact.
- Evidence for each root cause.
- Confidence level.
- Caveats and untested alternatives.
- Recommended actions.
- Follow-up measurement plan.

## Recommended Next Engineering Work

1. Add a typed `RCAReport` schema.
2. Add query safety checks before SQL execution.
3. Add unit tests for all analytics modules.
4. Add fixtures based on AdventureWorks known scenarios.
5. Add a single production entry point.
6. Add GitHub Actions with tests and secret scanning.
7. Add Application Insights dashboard templates.
8. Add deployment IaC for Azure Container Apps.
