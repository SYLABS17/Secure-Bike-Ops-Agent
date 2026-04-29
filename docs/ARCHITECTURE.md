# Multi-Agent RCA System Architecture

## System Overview

```
┌──────────────────────────────────────────────────────────────────────────────────────────┐
│                                    USER INTERFACE                                         │
│                                                                                           │
│    "Why did revenue drop 15% in Q4 compared to Q3?"                                      │
│                                                                                           │
└────────────────────────────────────────┬─────────────────────────────────────────────────┘
                                         │
                                         ▼
┌──────────────────────────────────────────────────────────────────────────────────────────┐
│                              AZURE AI FOUNDRY                                             │
│  ┌────────────────────────────────────────────────────────────────────────────────────┐  │
│  │                           ORCHESTRATOR AGENT                                        │  │
│  │                                                                                      │  │
│  │   • Understands user intent                                                         │  │
│  │   • Plans investigation workflow                                                    │  │
│  │   • Coordinates specialist agents                                                   │  │
│  │   • Synthesizes final results                                                       │  │
│  │                                                                                      │  │
│  └─────────────────────────────────────┬──────────────────────────────────────────────┘  │
│                                        │                                                  │
│            ┌───────────────────────────┼───────────────────────────┐                     │
│            │                           │                           │                     │
│            ▼                           ▼                           ▼                     │
│  ┌─────────────────┐         ┌─────────────────┐         ┌─────────────────┐            │
│  │  DATA RETRIEVAL │         │   HYPOTHESIS    │         │   RCA ANALYST   │            │
│  │     AGENT       │         │   GENERATOR     │         │     AGENT       │            │
│  │                 │         │                 │         │                 │            │
│  │ • Fabric Data   │         │ • 5 Whys        │         │ • Pareto        │            │
│  │   Agent queries │         │ • Fishbone      │         │ • Contribution  │            │
│  │ • SQL queries   │         │ • Mix/Volume/   │         │ • Anomaly       │            │
│  │ • Schema aware  │         │   Rate effects  │         │ • Trend         │            │
│  └────────┬────────┘         └────────┬────────┘         └────────┬────────┘            │
│           │                           │                           │                     │
│           │                           │                           │                     │
│           └───────────────────────────┼───────────────────────────┘                     │
│                                       │                                                  │
│            ┌──────────────────────────┼──────────────────────────┐                      │
│            │                          │                          │                      │
│            ▼                          ▼                          ▼                      │
│  ┌─────────────────┐        ┌─────────────────┐        ┌─────────────────┐             │
│  │   VALIDATOR     │        │    INSIGHT      │        │    REPORT       │             │
│  │     AGENT       │        │  SYNTHESIZER    │        │   GENERATOR     │             │
│  │                 │        │                 │        │                 │             │
│  │ • Data quality  │        │ • Connect dots  │        │ • Executive     │             │
│  │ • Logic checks  │        │ • Surface themes│        │   summary       │             │
│  │ • Bias detect   │        │ • Strategic     │        │ • Root causes   │             │
│  │                 │        │   implications  │        │ • Recommendations│            │
│  └─────────────────┘        └─────────────────┘        └─────────────────┘             │
│                                                                                          │
└──────────────────────────────────────────┬───────────────────────────────────────────────┘
                                           │
                      ┌────────────────────┼────────────────────┐
                      │                    │                    │
                      ▼                    ▼                    ▼
┌─────────────────────────┐  ┌─────────────────────────┐  ┌─────────────────────────┐
│   MICROSOFT FABRIC      │  │   ANALYSIS TOOLS        │  │   OBSERVABILITY         │
│                         │  │                         │  │                         │
│ • Data Agent (NL→SQL)   │  │ • Pareto Analysis       │  │ • Structured Logging    │
│ • SQL Analytics Endpoint│  │ • Contribution Analysis │  │ • Distributed Tracing   │
│ • Lakehouse (Delta)     │  │ • Anomaly Detection     │  │ • Metrics Collection    │
│ • Semantic Model        │  │ • Trend Analysis        │  │ • Azure Monitor         │
│                         │  │                         │  │                         │
└─────────────────────────┘  └─────────────────────────┘  └─────────────────────────┘
```

## Agent Responsibilities

### 1. Orchestrator Agent
**Role**: The conductor of the multi-agent symphony

**Responsibilities**:
- Parse user questions to understand business intent
- Create investigation plans
- Route tasks to appropriate specialist agents
- Manage conversation state
- Synthesize all findings into coherent results
- Ensure quality gates are met

**Key Prompts**:
- Investigation framework (problem → hypotheses → analysis → synthesis)
- Agent routing logic
- Quality criteria checklist

### 2. Data Retrieval Agent
**Role**: The data fetcher

**Responsibilities**:
- Interface with Fabric Data Agent for NL queries
- Execute SQL queries against Fabric SQL endpoint
- Validate data quality
- Structure data for downstream analysis

**Key Capabilities**:
- Natural language to SQL translation
- Schema awareness (knows AdventureWorks model)
- Period comparison queries
- Dimension breakdowns

### 3. Hypothesis Generator Agent
**Role**: The idea generator

**Responsibilities**:
- Generate testable hypotheses based on business context
- Apply structured frameworks (5 Whys, Fishbone)
- Prioritize hypotheses by likelihood and impact
- Define testing criteria for each hypothesis

**Hypothesis Categories**:
- Mix effects (product, customer, channel, geography)
- Volume effects (transaction count, customer count)
- Rate effects (pricing, discounts)
- Temporal effects (seasonality, trends)
- Operational effects (supply chain, capacity)
- External effects (competition, economic)

### 4. RCA Analyst Agent
**Role**: The statistician

**Responsibilities**:
- Test hypotheses with statistical methods
- Quantify root cause contributions
- Identify statistically significant patterns
- Validate findings with appropriate tests

**Analysis Methods**:
- Pareto analysis (80/20 rule)
- Contribution analysis (volume/mix/rate decomposition)
- Anomaly detection (z-score, IQR)
- Trend analysis (change point detection)

### 5. Validator Agent
**Role**: The quality checker

**Responsibilities**:
- Validate data quality (sample size, completeness)
- Check logical reasoning (no fallacies)
- Verify statistical validity
- Identify potential biases

**Validation Checks**:
- Sample size adequacy
- Assumption validity
- Confidence level appropriateness
- Causation vs correlation

### 6. Insight Synthesizer Agent
**Role**: The dot connector

**Responsibilities**:
- Connect findings across analyses
- Surface higher-order themes
- Identify strategic implications
- Generate "aha moments"

**Synthesis Levels**:
1. Pattern recognition (what patterns exist?)
2. Theme identification (what connects them?)
3. Implication mapping (what does this mean?)
4. Strategic insight (what opportunity/threat?)

### 7. Report Generator Agent
**Role**: The communicator

**Responsibilities**:
- Create executive summaries
- Rank and quantify root causes
- Provide actionable recommendations
- Communicate uncertainty appropriately

**Report Structure**:
1. Executive Summary (bottom line first)
2. Root Causes (ranked by impact)
3. Supporting Evidence
4. Recommendations
5. Confidence & Caveats

## Communication Flow

```
User Question
      │
      ▼
┌─────────────────┐
│  ORCHESTRATOR   │◄──────────────────────────────────────┐
└───────┬─────────┘                                        │
        │                                                  │
        │ 1. "Get revenue data by territory"               │
        ▼                                                  │
┌─────────────────┐                                        │
│ DATA RETRIEVAL  │────┐                                   │
└─────────────────┘    │                                   │
        ▲              │ Data returned                     │
        │              ▼                                   │
        │     ┌─────────────────┐                          │
        │     │   HYPOTHESIS    │                          │
        │     │   GENERATOR     │                          │
        │     └────────┬────────┘                          │
        │              │ 5-10 hypotheses                   │
        │              ▼                                   │
        │     ┌─────────────────┐                          │
        │     │   RCA ANALYST   │◄───── Analysis Tools     │
        │     └────────┬────────┘                          │
        │              │ Statistical findings              │
        │              ▼                                   │
        │     ┌─────────────────┐                          │
        │     │   VALIDATOR     │                          │
        │     └────────┬────────┘                          │
        │              │ Validated findings                │
        │              ▼                                   │
        │     ┌─────────────────┐                          │
        │     │    INSIGHT      │                          │
        │     │  SYNTHESIZER    │                          │
        │     └────────┬────────┘                          │
        │              │ Connected insights                │
        │              ▼                                   │
        │     ┌─────────────────┐                          │
        │     │    REPORT       │                          │
        │     │   GENERATOR     │──────────────────────────┘
        │     └────────┬────────┘
        │              │
        │              ▼
        │      Final Report
        │              │
        └──────────────┘
              (may request more data)
```

## Observability Architecture

```
┌───────────────────────────────────────────────────────────────────┐
│                     OBSERVABILITY LAYER                           │
│                                                                   │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐   │
│  │    LOGGING      │  │    TRACING      │  │    METRICS      │   │
│  │                 │  │                 │  │                 │   │
│  │ • Structured    │  │ • Investigation │  │ • Agent task    │   │
│  │   JSON logs     │  │   spans         │  │   counts        │   │
│  │ • Log levels    │  │ • Phase spans   │  │ • Duration      │   │
│  │ • Context       │  │ • Agent spans   │  │   histograms    │   │
│  │   propagation   │  │ • Tool spans    │  │ • Error rates   │   │
│  │                 │  │                 │  │ • Token usage   │   │
│  └────────┬────────┘  └────────┬────────┘  └────────┬────────┘   │
│           │                    │                    │             │
│           └────────────────────┼────────────────────┘             │
│                                │                                  │
│                                ▼                                  │
│                    ┌─────────────────────┐                       │
│                    │  AZURE MONITOR /    │                       │
│                    │  APPLICATION        │                       │
│                    │  INSIGHTS           │                       │
│                    └─────────────────────┘                       │
│                                                                   │
└───────────────────────────────────────────────────────────────────┘
```

## Data Flow

```
                     AdventureWorks Data
                            │
                            ▼
┌───────────────────────────────────────────────────────────────────┐
│                    MICROSOFT FABRIC                                │
│                                                                    │
│   ┌────────────────┐    ┌────────────────┐    ┌────────────────┐  │
│   │  RAW DATA      │───▶│  LAKEHOUSE     │───▶│ SEMANTIC MODEL │  │
│   │  (CSV/Parquet) │    │  (Delta Tables)│    │ (Data Agent)   │  │
│   └────────────────┘    └───────┬────────┘    └───────┬────────┘  │
│                                 │                      │           │
│                                 │                      │           │
│                         ┌───────┴───────┐      ┌──────┴──────┐    │
│                         │ SQL Endpoint  │      │ Data Agent  │    │
│                         │ (T-SQL)       │      │ (NL Queries)│    │
│                         └───────┬───────┘      └──────┬──────┘    │
│                                 │                      │           │
└─────────────────────────────────┼──────────────────────┼───────────┘
                                  │                      │
                                  └──────────┬───────────┘
                                             │
                                             ▼
                                    RCA Agent System
```

## Deployment Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                        AZURE CLOUD                                │
│                                                                   │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │                    Azure AI Foundry                          │ │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │ │
│  │  │ GPT-4o      │  │ Agent       │  │ Project     │         │ │
│  │  │ Deployment  │  │ Runtime     │  │ Workspace   │         │ │
│  │  └─────────────┘  └─────────────┘  └─────────────┘         │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                                                                   │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │                  Azure Container Apps                        │ │
│  │  ┌─────────────────────────────────────────────────────┐    │ │
│  │  │              RCA Agent API                           │    │ │
│  │  │  • FastAPI                                           │    │ │
│  │  │  • Multi-agent orchestrator                          │    │ │
│  │  │  • Tool handlers                                     │    │ │
│  │  └─────────────────────────────────────────────────────┘    │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                                                                   │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │                   Microsoft Fabric                           │ │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │ │
│  │  │ Lakehouse   │  │ SQL         │  │ Data        │         │ │
│  │  │ (Delta)     │  │ Endpoint    │  │ Agent       │         │ │
│  │  └─────────────┘  └─────────────┘  └─────────────┘         │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                                                                   │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │                   Supporting Services                        │ │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │ │
│  │  │ Key Vault   │  │ App         │  │ Container   │         │ │
│  │  │ (Secrets)   │  │ Insights    │  │ Registry    │         │ │
│  │  └─────────────┘  └─────────────┘  └─────────────┘         │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                                                                   │
└──────────────────────────────────────────────────────────────────┘
```

## Key Design Decisions

### 1. Why Multi-Agent vs Single Agent?

| Aspect | Single Agent | Multi-Agent |
|--------|--------------|-------------|
| **Complexity Handling** | Struggles with multi-step reasoning | Each agent specializes in one task |
| **Prompt Management** | One massive prompt | Focused, manageable prompts |
| **Debugging** | Hard to trace failures | Clear agent-level tracing |
| **Scalability** | Token limits constrain | Agents work in parallel |
| **Expertise** | Jack of all trades | Master of one |

### 2. Why Azure AI Foundry?

- **Managed Agents**: Built-in agent runtime, thread management
- **Tool Integration**: Native function calling
- **Enterprise Ready**: Authentication, monitoring, compliance
- **Fabric Integration**: Same ecosystem, easier auth

### 3. Why This Agent Configuration?

- **Orchestrator**: Central coordinator prevents chaos
- **Data Retrieval**: Separates data logic from analysis logic
- **Hypothesis Generator**: Creative thinking separate from analytical
- **RCA Analyst**: Statistical rigor isolated
- **Validator**: QA before presentation
- **Synthesizer**: Holistic view beyond individual findings
- **Report Generator**: Communication expertise

### 4. Observability Choices

- **Structured Logging**: JSON for parseability, context propagation
- **OpenTelemetry**: Industry standard, vendor agnostic
- **Azure Monitor**: Native Azure integration, dashboards
- **Metrics**: Performance tracking, cost monitoring
