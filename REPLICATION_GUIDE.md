# RCA Agent Replication Guide

Complete guide to replicate the Root Cause Analysis (RCA) Multi-Agent System.

## Table of Contents

1. [Overview](#overview)
2. [Prerequisites](#prerequisites)
3. [Azure AI Foundry Setup](#azure-ai-foundry-setup)
4. [Local Project Setup](#local-project-setup)
5. [Agent Creation](#agent-creation)
6. [Databricks SQL Integration](#databricks-data-agent-integration)
7. [Running the Application](#running-the-application)
8. [Troubleshooting](#troubleshooting)

---

## Overview

This RCA Agent is a multi-agent system that performs Root Cause Analysis on business questions. It uses 7 specialized agents coordinated by an orchestrator:

| Agent | Role |
|-------|------|
| **Orchestrator** | Coordinates the investigation flow |
| **DataRetrivalAgent** | Retrieves business data (integrates with Databricks) |
| **HypothesisGeneratorAgent** | Generates testable hypotheses |
| **RCAAnalysisAgent** | Performs statistical analysis |
| **ValidationAgent** | Validates findings |
| **InsightSynthesizerAgent** | Synthesizes insights |
| **ReportGeneratorAgent** | Creates executive reports |

### Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Streamlit UI                              │
│                    (app_clean.py)                           │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                   RCA Orchestrator                          │
│               (src/agents/orchestrator.py)                  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                 Azure AI REST Client                        │
│              (src/clients/azure_ai_client.py)              │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│              Azure AI Foundry Project                       │
│                                                             │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐          │
│  │Orchestr │ │ Data    │ │Hypothes │ │ RCA     │          │
│  │  ator   │ │Retrieval│ │Generator│ │Analyst  │          │
│  └─────────┘ └────┬────┘ └─────────┘ └─────────┘          │
│                   │                                        │
│              ┌────▼────┐                                   │
│              │ Databricks  │                                   │
│              │Data Tool│                                   │
│              └─────────┘                                   │
└─────────────────────────────────────────────────────────────┘
```

---

## Prerequisites

### Required Accounts

- [ ] **Azure Subscription** with contributor access
- [ ] **Azure Databricks** workspace (optional, for data integration)
- [ ] **Python 3.10+** installed locally

### Required Permissions

- Azure AI Foundry: `Cognitive Services OpenAI Contributor`
- Databricks (if using): Workspace admin or contributor

---

## Azure AI Foundry Setup

### Step 1: Create AI Foundry Resource

1. Go to [Azure Portal](https://portal.azure.com)
2. Search for "Azure AI Foundry"
3. Click **Create** > **AI Foundry**
4. Fill in:
   - **Resource name**: e.g., `rca-agent-foundry`
   - **Region**: Select your preferred region
   - **Pricing tier**: Standard
5. Click **Review + Create** > **Create**

### Step 2: Create a Project

1. Go to [AI Foundry Studio](https://ai.azure.com)
2. Select your resource
3. Click **+ New Project**
4. Name: e.g., `rca-project`
5. Click **Create**

### Step 3: Enable API Key Authentication

⚠️ **CRITICAL**: API key auth must be enabled on the project!

1. In AI Foundry Studio, go to your project
2. Click **Settings** (gear icon)
3. Ensure **API key authentication** is **Enabled**
4. If disabled, create a new project with it enabled

### Step 4: Get Your Credentials

From the project settings, copy:

```
Endpoint: https://<resource-name>.services.ai.azure.com/api/projects/<project-name>
API Key:  <your-api-key>
```

### Step 5: Deploy a Model

1. In your project, go to **Models + endpoints**
2. Click **+ Deploy model**
3. Select **gpt-4** or **gpt-4o**
4. Note the deployment name (e.g., `gpt-4-chat`)

---

## Local Project Setup

### Step 1: Clone or Create Project

```bash
# Clone existing repo OR create new directory
mkdir rca-agent
cd rca-agent
```

### Step 2: Create Virtual Environment

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux/Mac
python -m venv venv
source venv/bin/activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

**requirements.txt:**
```txt
streamlit>=1.28.0
python-dotenv>=1.0.0
httpx>=0.25.0
asyncio>=3.4.3
PyYAML>=6.0
```

### Step 4: Create Environment File

Create `.env` in the project root:

```env
# Azure AI Foundry Configuration
AZURE_AI_ENDPOINT=https://your-resource.services.ai.azure.com/api/projects/your-project
AZURE_AI_API_KEY=your-api-key-here
AZURE_AI_MODEL_DEPLOYMENT=gpt-4-chat

# Azure Databricks (Optional)
DATABRICKS_SERVER_HOSTNAME=
DATABRICKS_HTTP_PATH=
DATABRICKS_HTTP_PATH=

# Application Settings
DEBUG=false
LOG_LEVEL=INFO
```

### Step 5: Project Structure

Ensure you have this structure:

```
rca-agent/
├── .env
├── app_clean.py           # Main Streamlit app
├── requirements.txt
├── REPLICATION_GUIDE.md
└── src/
    ├── __init__.py
    ├── config/
    │   ├── __init__.py
    │   └── settings.py    # Configuration management
    ├── clients/
    │   ├── __init__.py
    │   └── azure_ai_client.py  # REST API client
    └── agents/
        ├── __init__.py
        ├── registry.py    # Agent definitions
        └── orchestrator.py # Investigation flow
```

---

## Agent Creation

### Option 1: Automatic Creation (Recommended)

Run the setup script to create all agents:

```bash
python scripts/setup_agents_api.py
```

### Option 2: Manual Creation via REST API

Use this Python script to create agents:

```python
import httpx
import os
from dotenv import load_dotenv

load_dotenv()

ENDPOINT = os.getenv("AZURE_AI_ENDPOINT")
API_KEY = os.getenv("AZURE_AI_API_KEY")
MODEL = os.getenv("AZURE_AI_MODEL_DEPLOYMENT")

headers = {
    "api-key": API_KEY,
    "Content-Type": "application/json"
}

AGENTS = [
    {
        "name": "OrchestratorAgent",
        "instructions": "You coordinate RCA investigations by delegating tasks to specialized agents."
    },
    {
        "name": "DataRetrivalAgent",
        "instructions": "You retrieve and analyze business data for RCA investigations."
    },
    {
        "name": "HypothesisGeneratorAgent",
        "instructions": "You generate testable hypotheses using 5 Whys, Fishbone, and Mix/Volume/Rate analysis."
    },
    {
        "name": "RCAAnalysisAgent",
        "instructions": "You perform statistical analysis including Pareto, contribution, and anomaly detection."
    },
    {
        "name": "ValidationAgent",
        "instructions": "You validate RCA findings for quality, accuracy, and logical consistency."
    },
    {
        "name": "InsightSynthesizerAgent",
        "instructions": "You synthesize insights across analyses to find patterns and strategic implications."
    },
    {
        "name": "ReportGeneratorAgent",
        "instructions": "You generate executive RCA reports with recommendations."
    }
]

for agent in AGENTS:
    response = httpx.post(
        f"{ENDPOINT}/assistants",
        headers=headers,
        params={"api-version": "2024-12-01-preview"},
        json={
            "model": MODEL,
            "name": agent["name"],
            "instructions": agent["instructions"]
        }
    )
    print(f"{agent['name']}: {response.status_code}")
    if response.status_code == 200:
        print(f"  ID: {response.json()['id']}")
```

### Option 3: Create via AI Foundry Portal

1. Go to [AI Foundry Studio](https://ai.azure.com)
2. Navigate to your project > **Agents**
3. For each agent:
   - Click **+ New Agent**
   - Enter the name (e.g., `DataRetrivalAgent`)
   - Select your model deployment
   - Enter the system instructions
   - Click **Create**

---

## Databricks SQL Integration

If you want to connect to Azure Databricks for real business data:

### Step 1: Create Databricks SQL

1. Go to [Azure Databricks](https://app.databricks.microsoft.com)
2. Open your workspace
3. Create a new **AI Skill** (SQL Warehouse)
4. Configure it to access your datasets

### Step 2: Get Databricks Credentials

From your AI Skill:
- **Server hostname**: From the URL or settings
- **Agent ID** (Skill ID): From the skill properties
- **URL**: Full endpoint URL

### Step 3: Attach to Azure AI Agent

1. In AI Foundry, go to your **DataRetrivalAgent**
2. Click **Tools** > **+ Add tool**
3. Select **Azure Databricks**
4. Enter your Databricks workspace and skill IDs
5. Click **Save**

### Step 4: Update Environment

Add to `.env`:
```env
DATABRICKS_SERVER_HOSTNAME=your-workspace-id
DATABRICKS_HTTP_PATH=your-skill-id
DATABRICKS_HTTP_PATH=https://api.databricks.microsoft.com/v1/workspaces/xxx/aiskills/xxx/query
```

---

## Running the Application

### Start the App

```bash
streamlit run app_clean.py
```

The app opens at http://localhost:8501

### Using the App

1. **Discover Agents**: Click "Discover Agents" in the sidebar
2. **Enter Question**: Type your business question
3. **Investigate**: Click "Investigate" to start
4. **View Results**: See the report and phase details

### Example Questions

- "Why did revenue decrease by 15% this quarter?"
- "What caused the spike in customer churn?"
- "Why are sales lower in the Northeast region?"

---

## Troubleshooting

### "Connection refused" or 401 Unauthorized

**Cause**: Wrong endpoint or API key

**Fix**:
1. Verify endpoint format: `https://<resource>.services.ai.azure.com/api/projects/<project>`
2. Regenerate API key in portal
3. Ensure API key auth is enabled on project

### "No agents found"

**Cause**: Agents not created or wrong project

**Fix**:
1. Run `scripts/setup_agents_api.py` to create agents
2. Verify endpoint points to correct project
3. Check agents exist in AI Foundry portal

### "Model not found"

**Cause**: Model deployment name mismatch

**Fix**:
1. In AI Foundry, go to **Models + endpoints**
2. Copy the exact deployment name
3. Update `AZURE_AI_MODEL_DEPLOYMENT` in `.env`

### Databricks 404 Error

**Cause**: Databricks tool not properly attached

**Fix**:
1. Attach Databricks as a **tool** in AI Foundry (not direct API)
2. Go to DataRetrivalAgent > Tools > Add Azure Databricks
3. Enter correct server hostname and skill ID

### Slow Response Times

**Cause**: Model or network latency

**Fix**:
1. Use gpt-4o-mini for faster responses
2. Check Azure region matches your location
3. Add timeout handling in code

---

## Module Reference

### src/config/settings.py

Configuration management using dataclasses:

```python
from src.config import settings

# Access values
endpoint = settings.azure_ai.endpoint
api_key = settings.azure_ai.api_key
model = settings.azure_ai.model_deployment
```

### src/clients/azure_ai_client.py

REST API client for Azure AI:

```python
from src.clients import AzureAIClient

client = AzureAIClient()

# List agents
agents = client.list_agents()

# Create agent
agent = client.create_agent("MyAgent", "Instructions here")

# Run agent
response = await client.run_agent(agent_id, "Hello!")
```

### src/agents/registry.py

Agent management:

```python
from src.agents import AgentRegistry

registry = AgentRegistry()
registry.discover()  # Find existing agents
registry.ensure_all_exist()  # Create missing agents

# Get agent by role
agent_id = registry.get_agent_id("data_retrieval")
```

### src/agents/orchestrator.py

Run investigations:

```python
from src.agents import RCAOrchestrator

orchestrator = RCAOrchestrator()
result = await orchestrator.investigate("Why did sales drop?")

print(result.report)
print(result.analysis)
```

---

## Support

For issues:
1. Check the troubleshooting section
2. Review logs in the terminal
3. Verify all environment variables are set
4. Ensure Azure permissions are correct

---

*Last updated: January 2025*
