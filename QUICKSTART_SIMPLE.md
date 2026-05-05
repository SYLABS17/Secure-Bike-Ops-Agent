# 🚀 Quick Start - Auto-Discovery RCA Agent

## You Only Need ONE Thing!

| Setting | Where to Get It |
|---------|-----------------|
| `AZURE_AI_PROJECT_CONNECTION_STRING` | Azure AI Foundry → Project → Settings → Properties |

**Everything else is auto-discovered!** ✨

---

## Setup (1 minute)

### Step 1: Set your connection string
```powershell
# Option A: Create .env file
echo "AZURE_AI_PROJECT_CONNECTION_STRING=your-connection-string" > .env

# Option B: Set environment variable
$env:AZURE_AI_PROJECT_CONNECTION_STRING = "your-connection-string"
```

### Step 2: Install dependencies
```powershell
pip install -r requirements.txt
```

### Step 3: Login to Azure
```powershell
az login
```

### Step 4: Run!

**Option A: Web App (Recommended)**
```powershell
streamlit run app_auto.py
```

**Option B: Command Line**
```powershell
python run_auto.py "Why did revenue drop last quarter?"
```

**Option C: Discover Config Only**
```powershell
python run_auto.py --discover
```

**Option D: Auto-Create Missing Agents**
```powershell
python run_auto.py --create-agents --discover
# Or run with auto-create:
python run_auto.py --create-agents "Why did revenue drop?"
```

---

## 🔧 Auto-Create Agents Feature

The system can **automatically create missing agents** in your AI Foundry project!

### How It Works

1. **Discover**: Lists existing agents in your project
2. **Match**: Maps agents to roles (data_retrieval, hypothesis_generator, etc.)
3. **Create**: Creates any missing agents with proper system prompts

### Create Missing Agents

**Via CLI:**
```powershell
# Just discover (don't create)
python run_auto.py --discover

# Discover and create missing
python run_auto.py --create-agents --discover

# Run investigation with auto-create
python run_auto.py --create-agents "Your question here"
```

**Via Web App:**
1. Open `app_auto.py`
2. Click "🔧 Auto-Create" in the sidebar
3. Or check "Auto-create Agents" before running an investigation

**Via Python:**
```python
from src.agent.auto_discovery_orchestrator import ConfigDiscovery

# Discover and create missing agents
discovery = ConfigDiscovery(connection_string)
config = discovery.discover_all(create_missing=True)
```

### Agent Prompts

When creating agents, the system uses detailed prompts from `config/multi_agent_prompts.yaml`:

| Agent | Purpose |
|-------|---------|
| **Orchestrator** | Coordinates investigation, routes to specialists |
| **Data Retrieval** | Fetches and structures business data |
| **Hypothesis Generator** | Creates testable hypotheses (5 Whys, Fishbone) |
| **RCA Analyst** | Statistical analysis (Pareto, contribution, anomaly) |
| **Validator** | Quality checks (bias detection, logic validation) |
| **Insight Synthesizer** | Connects dots, generates strategic insights |
| **Report Generator** | Creates executive summary with recommendations |

---

## What Gets Auto-Discovered?

| Component | How It's Found |
|-----------|----------------|
| **Agents** | Lists all agents in your AI Foundry project |
| **Agent Roles** | Matches agent names to roles (data_retrieval, hypothesis_generator, etc.) |
| **Model** | Uses `gpt-4o` by default |
| **Tenant ID** | Retrieved from Azure CLI |

### Agent Name Matching

The system matches your agents by name patterns:

| Role | Matches Names Containing |
|------|--------------------------|
| orchestrator | "orchestrat", "coordinator", "main" |
| data_retrieval | "data", "retriev", "fetch" |
| hypothesis_generator | "hypothesis", "idea", "generator" |
| rca_analyst | "analyst", "rca", "statistic" |
| validator | "validat", "quality", "check" |
| insight_synthesizer | "insight", "synthesi" |
| report_generator | "report", "summary", "output" |

---

## Optional: Add Databricks SQL

For natural language data queries, add these to `.env`:

```env
DATABRICKS_SERVER_HOSTNAME=your-workspace-guid
DATABRICKS_HTTP_PATH=your-data-agent-guid
```

Without Databricks SQL, the system still works - it just won't have real-time data access.

---

## Architecture (7 Agents)

```
User Question
     │
     ▼
┌─────────────────────────────────────────────────────────┐
│                    ORCHESTRATOR                          │
│              (Coordinates all agents)                    │
└────────────────────────┬────────────────────────────────┘
                         │
    ┌────────────────────┼────────────────────┐
    │                    │                    │
    ▼                    ▼                    ▼
┌─────────┐        ┌─────────┐        ┌─────────┐
│  DATA   │        │HYPOTHESIS│       │   RCA   │
│RETRIEVAL│        │GENERATOR │       │ ANALYST │
└────┬────┘        └────┬─────┘       └────┬────┘
     │                  │                  │
     │    ┌─────────────┼─────────────┐    │
     │    │             │             │    │
     ▼    ▼             ▼             ▼    ▼
┌─────────┐        ┌─────────┐        ┌─────────┐
│VALIDATOR│        │ INSIGHT │        │ REPORT  │
│         │        │SYNTHESIZER│      │GENERATOR│
└─────────┘        └─────────┘        └────┬────┘
                                           │
                                           ▼
                                     Final Report
```

---

## Files

| File | Description |
|------|-------------|
| `app_auto.py` | Web app with auto-discovery |
| `run_auto.py` | CLI runner with auto-discovery |
| `src/agent/auto_discovery_orchestrator.py` | Core auto-discovery orchestrator |
| `config/multi_agent_prompts.yaml` | Agent system prompts for auto-creation |
| `.env.simple` | Minimal config template |

---

## Troubleshooting

### "No agents found"
- Use `--create-agents` flag to auto-create them
- Or manually create agents in your AI Foundry project

### "Authentication failed"
- Run `az login` to authenticate with Azure

### "Databricks query failed"
- Set `DATABRICKS_SERVER_HOSTNAME` and `DATABRICKS_HTTP_PATH`
- Or the system will work without real-time data

---

## Connection String Format

```
https://<region>.api.azureml.ms;<subscription-id>;<resource-group>;<project-name>
```

Example:
```
https://<region>.api.azureml.ms;<subscription-id>;<resource-group>;<project-name>
```
