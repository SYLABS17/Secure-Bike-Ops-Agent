# 🔍 Enterprise Root Cause Analysis (RCA) Agent

## Azure AI Foundry + Microsoft Fabric Integration

A production-grade, AI-powered Root Cause Analysis agent that leverages Azure AI Foundry's agent capabilities to investigate business anomalies, identify root causes, and provide actionable recommendations.

---

## 🎯 Overview

This RCA Agent is designed for enterprise scenarios where business teams need to quickly understand **why** key metrics are changing. Instead of manually slicing data across dozens of dimensions, the agent automatically:

1. **Understands** the business question in natural language
2. **Generates** hypotheses based on domain knowledge
3. **Queries** your data warehouse systematically
4. **Analyzes** patterns using statistical methods
5. **Identifies** the most likely root causes
6. **Recommends** actionable next steps

### Key Features

- 🤖 **Conversational Interface** - Ask questions like "Why did sales drop 20% last month?"
- 📊 **Multi-Dimensional Analysis** - Automatically drills into regions, products, customers, time periods
- 🔬 **Statistical Rigor** - Uses Pareto analysis, contribution analysis, and anomaly detection
- 🎯 **Hypothesis-Driven** - Follows structured RCA methodologies (5 Whys, Fishbone)
- 📈 **Impact Quantification** - Ranks root causes by their contribution to the issue
- 💡 **Actionable Insights** - Provides specific recommendations, not just findings

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           Azure AI Foundry                                   │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                        RCA Agent                                      │    │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │    │
│  │  │ SQL Query   │  │ Statistics  │  │ Time Series │  │ Dimension   │ │    │
│  │  │ Tool        │  │ Tool        │  │ Tool        │  │ Drill Tool  │ │    │
│  │  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘ │    │
│  └─────────┼────────────────┼────────────────┼────────────────┼────────┘    │
│            │                │                │                │              │
│            └────────────────┴────────────────┴────────────────┘              │
│                                      │                                       │
└──────────────────────────────────────┼───────────────────────────────────────┘
                                       │
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                        Microsoft Fabric                                      │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                    Lakehouse / SQL Endpoint                          │    │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │    │
│  │  │ Sales       │  │ Products    │  │ Customers   │  │ Territory   │ │    │
│  │  │ Orders      │  │ Categories  │  │ Segments    │  │ Regions     │ │    │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘ │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 📁 Project Structure

```
rca-agent/
├── src/
│   ├── agent/                 # Core agent logic
│   │   ├── __init__.py
│   │   ├── rca_agent.py       # Main agent orchestration
│   │   ├── prompts.py         # System prompts and templates
│   │   └── reasoning.py       # RCA reasoning engine
│   │
│   ├── tools/                 # Azure AI Foundry tools
│   │   ├── __init__.py
│   │   ├── sql_query_tool.py  # Fabric SQL queries
│   │   ├── statistics_tool.py # Statistical analysis
│   │   ├── timeseries_tool.py # Time series analysis
│   │   ├── dimension_tool.py  # Dimension drill-down
│   │   └── visualization_tool.py
│   │
│   ├── analytics/             # Analysis engines
│   │   ├── __init__.py
│   │   ├── pareto.py          # Pareto analysis
│   │   ├── contribution.py    # Contribution analysis
│   │   ├── anomaly.py         # Anomaly detection
│   │   └── correlation.py     # Correlation analysis
│   │
│   ├── data/                  # Data layer
│   │   ├── __init__.py
│   │   ├── fabric_connector.py
│   │   ├── schema_registry.py
│   │   └── query_builder.py
│   │
│   ├── api/                   # API layer
│   │   ├── __init__.py
│   │   ├── main.py            # FastAPI application
│   │   ├── routes.py          # API endpoints
│   │   └── models.py          # Pydantic models
│   │
│   └── utils/                 # Utilities
│       ├── __init__.py
│       ├── logging.py
│       ├── caching.py
│       └── metrics.py
│
├── config/
│   ├── settings.py            # Application settings
│   ├── prompts.yaml           # Prompt templates
│   └── schema.yaml            # Data schema definitions
│
├── infra/
│   ├── bicep/                 # Azure Bicep templates
│   └── terraform/             # Terraform alternative
│
├── tests/
│   ├── unit/
│   └── integration/
│
├── docs/
│   ├── architecture.md
│   ├── deployment.md
│   └── usage.md
│
├── scripts/
│   ├── deploy.sh
│   └── setup_agent.py
│
├── requirements.txt
├── pyproject.toml
└── README.md
```

---

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- Azure subscription with:
  - Azure AI Foundry (AI Services)
  - Microsoft Fabric workspace with Lakehouse
- Service Principal or Managed Identity for authentication

### Installation

```bash
# Clone the repository
git clone <your-repo-url>
cd rca-agent

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set up environment variables
cp .env.example .env
# Edit .env with your Azure credentials
```

### Configuration

1. **Azure AI Foundry Setup**
   ```bash
   # Deploy infrastructure
   az deployment group create \
     --resource-group <your-rg> \
     --template-file infra/bicep/main.bicep \
     --parameters @infra/bicep/parameters.json
   ```

2. **Create the Agent**
   ```bash
   python scripts/setup_agent.py
   ```

3. **Run the API**
   ```bash
   uvicorn src.api.main:app --host 0.0.0.0 --port 8000
   ```

---

## 💬 Usage Examples

For the detailed business case, ROI model, operating model, and AdventureWorks Lakehouse implementation plan, see [docs/BUSINESS_CASE.md](docs/BUSINESS_CASE.md).

### Example 1: Sales Drop Investigation

```python
from src.agent import RCAAgent

agent = RCAAgent()

response = agent.investigate(
    question="Why did our revenue drop 15% in Q4 2024 compared to Q3?",
    context={
        "metric": "revenue",
        "baseline_period": "Q3 2024",
        "comparison_period": "Q4 2024"
    }
)

print(response.root_causes)      # Ranked list of causes
print(response.recommendations)  # Actionable next steps
```

### Example 2: Product Performance Analysis

```python
response = agent.investigate(
    question="Which products are underperforming and why?",
    context={
        "metric": "units_sold",
        "threshold": -20,  # 20% below expected
        "time_range": "last_90_days"
    }
)
```

### Example 3: Customer Churn Root Cause

```python
response = agent.investigate(
    question="What's causing increased customer churn in the Northeast region?",
    context={
        "metric": "customer_retention",
        "segment": "Northeast",
        "comparison": "other_regions"
    }
)
```

---

## 🔧 Tools Reference

### 1. SQL Query Tool
Executes queries against Fabric SQL endpoint with automatic schema awareness.

### 2. Statistics Tool
- Descriptive statistics
- Distribution analysis
- Significance testing

### 3. Time Series Tool
- Trend detection
- Seasonality analysis
- Change point detection

### 4. Dimension Drill Tool
- Multi-dimensional breakdown
- Contribution analysis
- Pareto identification

### 5. Visualization Tool
- Auto-generates charts for findings
- Exports to various formats

---

## 📊 RCA Methodology

The agent follows a structured RCA approach:

1. **Problem Definition** - Clearly articulate the metric deviation
2. **Hypothesis Generation** - Generate testable hypotheses
3. **Data Collection** - Query relevant dimensions
4. **Analysis** - Apply statistical methods
5. **Root Cause Identification** - Rank by impact
6. **Verification** - Validate findings
7. **Recommendations** - Suggest actions

---

## 🔐 Security

- Azure Managed Identity for authentication
- Key Vault for secrets management
- Private endpoints for data access
- Row-level security support
- Audit logging

---

## 📈 Monitoring

- Azure Application Insights integration
- Custom metrics for agent performance
- Token usage tracking
- Query performance monitoring

---

## 🤝 Contributing

See [CONTRIBUTING.md](docs/CONTRIBUTING.md) for guidelines.

---

## 📄 License

MIT License - See [LICENSE](LICENSE) for details.
