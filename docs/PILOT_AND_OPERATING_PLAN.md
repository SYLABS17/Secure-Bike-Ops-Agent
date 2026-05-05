# Pilot And Operating Plan

## Purpose

This document describes how to move the RCA Agent from AdventureWorks demonstration to a controlled business pilot and then to an operated production service.

## Pilot Objective

Validate that the RCA Agent can reduce time-to-answer for one recurring business metric investigation while maintaining evidence quality, governance, and stakeholder trust.

## Recommended Pilot Scope

Start narrow:

- One business owner.
- One metric family.
- One Databricks Lakehouse domain.
- One approved gold view or semantic model.
- Five to ten standard RCA questions.
- A small number of approved dimensions.

Example pilot:

```text
Metric family: Revenue and order volume
Domain: Sales operations
Data platform: Azure Databricks Lakehouse
Primary view: sales_revenue_rca
Dimensions: period, territory, product category, product subcategory, customer segment
Users: Sales operations and finance analysts
```

## Roles And Responsibilities

| Role | Responsibilities |
| --- | --- |
| Executive Sponsor | Owns business value and prioritization |
| Business Owner | Defines questions, approves findings, validates recommendations |
| Data Owner | Approves data sources, definitions, and access |
| Analytics Owner | Validates calculations and report quality |
| Platform Owner | Owns deployment, identity, secrets, monitoring, and reliability |
| Security Reviewer | Reviews data access, secret handling, and audit requirements |
| Agent Maintainer | Owns prompts, tools, tests, and releases |

## Pilot Phases

### Phase 1: Discovery

Duration: 3-5 business days.

Activities:

- Identify the recurring RCA problem.
- Confirm metric definitions.
- Confirm baseline and comparison periods.
- Identify dimensions and filters.
- Confirm source tables and data owner.
- Define success criteria.

Exit criteria:

- Pilot metric family documented.
- Stakeholders identified.
- Required data approved.
- Pilot questions drafted.

### Phase 2: Data Readiness

Duration: 1-2 weeks.

Activities:

- Load source data into Databricks.
- Create curated tables and gold views.
- Validate row counts and date ranges.
- Add schema metadata.
- Configure identity and read access.
- Test SQL endpoint queries.

Exit criteria:

- Gold view queryable.
- Data quality checks documented.
- Runtime identity has least-privilege read access.

### Phase 3: Agent Readiness

Duration: 1 week.

Activities:

- Configure Azure AI endpoint and model deployment.
- Create or validate Foundry agents.
- Tune prompts for the domain.
- Register allowed tools.
- Run pilot questions against test data.
- Capture outputs and issues.

Exit criteria:

- Five pilot questions produce usable draft reports.
- Known caveats are documented.
- Prompt changes are reviewed.

### Phase 4: Controlled Pilot

Duration: 2-4 weeks.

Activities:

- Run live business investigations.
- Compare agent output with analyst baseline.
- Track time savings and report quality.
- Review every report before business action.
- Log feedback and failure modes.

Exit criteria:

- Success metrics met or gaps understood.
- Business owner confirms usefulness.
- Production hardening backlog prioritized.

### Phase 5: Production Hardening

Duration: 2-6 weeks depending on enterprise standards.

Activities:

- Select final hosting model.
- Add CI/CD.
- Add secret scanning and unit tests.
- Add query allowlists and guardrails.
- Add Application Insights dashboards.
- Add incident and support process.
- Document release process.

Exit criteria:

- Production deployment approved.
- Monitoring and support are active.
- Security and data governance reviews complete.

## Operating Model

### Intake

New RCA domains should be onboarded through a lightweight intake form:

- Business owner.
- Metric family.
- Business questions.
- Source systems.
- Databricks workspace and Lakehouse.
- Approved dimensions.
- Data sensitivity.
- Required report audience.

### Release Management

Recommended release controls:

- Pull request review for code, prompts, and schema changes.
- Prompt regression tests for core scenarios.
- Unit tests for analytics tools.
- Secret scanning on every push.
- Versioned documentation for each onboarded domain.

### Monitoring

Track:

- Investigation volume.
- Success and failure rates.
- Duration by phase.
- Tool errors.
- Query timeouts.
- Token and model usage.
- User feedback.
- Report acceptance rate.

### Support

Support tiers:

| Tier | Owner | Examples |
| --- | --- | --- |
| Tier 1 | Business or analytics owner | Question wording, report interpretation |
| Tier 2 | Agent maintainer | Prompt issues, tool errors, schema mapping |
| Tier 3 | Platform owner | Deployment, identity, Azure AI, Databricks connectivity |

## Risk Register

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Agent overstates causality | Poor business decisions | Validator role, caveats, human approval |
| Data quality issue | Incorrect RCA | Data checks, row counts, date range validation |
| Query too broad or expensive | Performance or cost issue | Gold views, row limits, query timeouts, allowlists |
| Secret exposure | Security incident | Secret scanning, Key Vault, managed identity |
| Stakeholder distrust | Low adoption | Transparent evidence, report review, feedback loop |
| Scope creep | Delayed production | Start with one metric family and narrow dimensions |

## Go/No-Go Criteria

Go to production only if:

- Pilot business owner confirms value.
- Data owner approves the analytical surface.
- Security owner approves identity and secret handling.
- Analytics owner validates calculations.
- Platform owner confirms monitoring and support readiness.
- Agent reports include confidence and caveats.

## Production Definition Of Done

- Hosted service or approved app deployment is live.
- Runtime identity is least privilege.
- Secrets are stored outside source control.
- Telemetry is visible to support owners.
- RCA output schema is documented.
- Business users are trained.
- Support process is documented.
- First production domain has acceptance criteria and rollback plan.

## Expansion Strategy

After the first pilot succeeds, expand in this order:

1. Add more questions within the same metric family.
2. Add adjacent dimensions in the same domain.
3. Add another business metric in the same Lakehouse.
4. Add another domain with a separate approved gold view.
5. Add workflow integration for action tracking.

## Recommended First 30 Days

| Week | Focus | Outcome |
| --- | --- | --- |
| 1 | AdventureWorks demo and stakeholder alignment | Approved pilot candidate |
| 2 | Pilot data readiness | Gold view and schema ready |
| 3 | Agent tuning and pilot dry runs | Draft reports reviewed |
| 4 | Controlled live pilot | Measured feedback and production backlog |
