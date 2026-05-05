# Demo Runbook: AdventureWorks Revenue Decline RCA

## Purpose

This runbook gives a facilitator a complete script for demonstrating the RCA Agent as an end-to-end business use case. It is written for a 30-45 minute stakeholder demo.

## Demo Objective

Show how a business user can move from a vague revenue decline question to a quantified RCA report using Azure AI Foundry agents, Azure Databricks Lakehouse data, and deterministic analytics tools.

## Audience

- Executive sponsor.
- Sales operations leader.
- Finance analyst.
- Data and analytics owner.
- Platform or cloud engineering owner.

## Pre-Demo Checklist

### Repository

- Latest code pulled from GitHub.
- `.env` created locally from `.env.example`.
- No secrets committed to git.
- Python dependencies installed.

### Azure AI

- Azure AI endpoint configured.
- API key or identity authentication configured.
- Model deployment available.
- Required agents created or discoverable.

### Databricks

- Databricks workspace available.
- Lakehouse `RCAAdventureWorksLH` created.
- AdventureWorks tables loaded.
- Gold view `adventureworks_sales_rca` created.
- Runtime identity has read access.
- SQL endpoint and database name configured.

### Local Validation

Run:

```bash
python scripts/verify_setup.py
python scripts/validate_agents.py --verbose
```

## Demo Setup

Start the Streamlit app:

```bash
streamlit run app_simple.py
```

Alternative CLI path:

```bash
python scripts/run_multi_agent.py "Why did AdventureWorks revenue decline quarter over quarter?"
```

## Opening Talk Track

"This demo shows an end-to-end RCA workflow. Instead of asking analysts to manually slice data across dozens of dimensions, the RCA Agent coordinates specialized AI agents and deterministic tools. The system retrieves governed Databricks data, generates hypotheses, quantifies drivers, validates findings, and produces an executive-ready report."

## Scenario

AdventureWorks leadership sees a revenue decline in the quarterly business review. The executive sponsor asks:

```text
Why did revenue decline in the current quarter compared with the previous quarter, and what should we do about it?
```

## Demo Flow

### Step 1: Show The Business Question

Show the user question in the app or CLI.

Key point:

- Business users can start with plain language.
- The agent translates the question into metric, period, and dimension requirements.

### Step 2: Show The Architecture

Open [architecture.md](architecture.md) or summarize the layers:

- Experience layer.
- Orchestration layer.
- Agent layer.
- Tool layer.
- Databricks data layer.
- Observability and governance.

Key point:

- Models reason and explain.
- Tools calculate.
- Databricks governs data.

### Step 3: Show The Data Foundation

Open [BUSINESS_CASE.md](BUSINESS_CASE.md) and show the AdventureWorks Lakehouse section.

Key point:

- Demo data is realistic but safe.
- Production would use approved gold views.

### Step 4: Run The Investigation

Use one of these prompts:

```text
Investigate why AdventureWorks revenue declined in the current quarter compared with the previous quarter. Quantify the variance by territory, product category, product subcategory, and customer. Identify the top root causes, explain the evidence, state confidence and caveats, and recommend actions.
```

Short version:

```text
Why did AdventureWorks revenue decline quarter over quarter?
```

### Step 5: Explain The Agent Phases

As results are generated, narrate:

1. Orchestrator identifies the investigation plan.
2. Data Retrieval queries Databricks.
3. Hypothesis Generator proposes possible causes.
4. RCA Analyst tests those causes quantitatively.
5. Validator checks evidence and caveats.
6. Report Generator creates the final business summary.

### Step 6: Show Expected Report Shape

Open [../examples/sample_rca_report.md](../examples/sample_rca_report.md).

Key point:

- Business leaders receive a ranked answer, not raw query output.
- The report includes caveats and recommended next actions.

### Step 7: Discuss Production Controls

Open [approach.md](approach.md) and show:

- Query safety approach.
- Security approach.
- Observability approach.
- Deployment approach.

Key point:

- This is designed for governed production evolution, not a one-off demo.

## Recommended Demo Timing

| Segment | Duration |
| --- | --- |
| Business problem | 5 minutes |
| Architecture overview | 5 minutes |
| Data foundation | 5 minutes |
| Live or simulated RCA run | 10-15 minutes |
| Report walkthrough | 10 minutes |
| Production path and Q&A | 10 minutes |

## Questions To Ask Stakeholders

- Which recurring business review questions take the most analyst time?
- Which metric family should be the first production pilot?
- Which dimensions are approved for analysis?
- What caveats must always appear in executive reporting?
- Who signs off on RCA findings before action?
- Which systems should receive follow-up actions?

## Demo Success Criteria

The demo succeeds if stakeholders agree that:

- The use case is understandable.
- The architecture is credible.
- The report format is useful.
- The Lakehouse data path is feasible.
- A narrow production pilot can be defined.

## Fallback Plan

If live Azure AI or Databricks access is unavailable:

1. Show the architecture document.
2. Show the business case.
3. Walk through the scenario JSON.
4. Show the sample RCA report.
5. Explain where live tool output would appear.

## Post-Demo Actions

- Capture stakeholder feedback.
- Choose one production pilot metric.
- Identify required source tables and approved dimensions.
- Confirm data owner and business owner.
- Define success metrics and timeline.
- Schedule a technical readiness review.
