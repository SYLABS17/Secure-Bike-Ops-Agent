# Quick Start: Manual Agent Setup

This guide walks you through setting up the Multi-Agent RCA system using manually created agents in Azure AI Foundry.

## Prerequisites

- Azure subscription with Azure AI Foundry access
- Azure Databricks workspace with AdventureWorks data loaded
- Python 3.11+
- The prompts from `config/multi_agent_prompts.yaml`

## Step 1: Create Agents in AI Foundry

Go to [Azure AI Foundry](https://ai.azure.com) and navigate to your project.

### Agent 1: RCA Orchestrator

1. Click **Agents** → **+ Create Agent**
2. **Name**: `rca-orchestrator`
3. **Model**: `gpt-4o`
4. **Instructions**: Copy from `multi_agent_prompts.yaml` → `orchestrator.system_prompt`
5. Click **Create**
6. **Copy the Agent ID** (format: `asst_xxxxxxxx`)

### Agent 2: Data Retrieval Agent

1. **Name**: `data-retrieval-agent`
2. **Model**: `gpt-4o`
3. **Instructions**: Copy from `multi_agent_prompts.yaml` → `data_retrieval.system_prompt`
4. **Copy the Agent ID**

### Agent 3: Hypothesis Generator

1. **Name**: `hypothesis-generator`
2. **Model**: `gpt-4o`
3. **Instructions**: Copy from `multi_agent_prompts.yaml` → `hypothesis_generator.system_prompt`
4. **Copy the Agent ID**

### Agent 4: RCA Analyst

1. **Name**: `rca-analyst`
2. **Model**: `gpt-4o`
3. **Instructions**: Copy from `multi_agent_prompts.yaml` → `rca_analyst.system_prompt`
4. **Add Tools** (Optional - for SQL queries):
   - Function: `execute_sql_query` with parameters `query` (string), `max_rows` (integer)
5. **Copy the Agent ID**

### Agent 5: Report Generator

1. **Name**: `report-generator`
2. **Model**: `gpt-4o`
3. **Instructions**: Copy from `multi_agent_prompts.yaml` → `report_generator.system_prompt`
4. **Copy the Agent ID**

### Agent 6: Validator (Optional)

1. **Name**: `validator`
2. **Model**: `gpt-4o`
3. **Instructions**: Copy from `multi_agent_prompts.yaml` → `validator.system_prompt`
4. **Copy the Agent ID**

### Agent 7: Insight Synthesizer (Optional)

1. **Name**: `insight-synthesizer`
2. **Model**: `gpt-4o`
3. **Instructions**: Copy from `multi_agent_prompts.yaml` → `insight_synthesizer.system_prompt`
4. **Copy the Agent ID**

## Step 2: Configure Environment

```bash
# Copy template
cp .env.example .env

# Edit with your values
nano .env
```

Add your HTTP paths:

```env
# Azure AI Foundry
AZURE_AI_PROJECT_CONNECTION_STRING=https://eastus.api.azureml.ms;sub-id;rg;project

# Agent IDs (paste from AI Foundry)
AGENT_ORCHESTRATOR_ID=asst_abc123...
AGENT_DATA_RETRIEVAL_ID=asst_def456...
AGENT_HYPOTHESIS_ID=asst_ghi789...
AGENT_RCA_ANALYST_ID=asst_jkl012...
AGENT_REPORT_GENERATOR_ID=asst_mno345...

# Optional
AGENT_VALIDATOR_ID=asst_pqr678...
AGENT_INSIGHT_SYNTHESIZER_ID=asst_stu901...
```

## Step 3: Validate Setup

```bash
# Install dependencies
pip install -r requirements.txt

# Run validation
python scripts/validate_agents.py --verbose

# Test individual agents
python scripts/validate_agents.py --test-agent orchestrator
python scripts/validate_agents.py --test-all
```

Expected output:

```
✅ PASSED Connection String: Found valid connection string
✅ PASSED Agent IDs: Found 7 HTTP paths configured
✅ PASSED AI Foundry Connection: Successfully connected
✅ PASSED Agent: RCA Orchestrator: Found agent 'rca-orchestrator'
✅ PASSED Agent: Data Retrieval Agent: Found agent 'data-retrieval-agent'
...

🎉 All validations passed! Your agents are ready.
```

## Step 4: Run the Web App

```bash
# Option 1: Use the script
chmod +x scripts/run_webapp.sh
./scripts/run_webapp.sh

# Option 2: Run directly
streamlit run app.py
```

Open http://localhost:8501 in your browser.

## Step 5: Run an Investigation

1. Select or type a business question
2. Click **🚀 Start Investigation**
3. Watch the phases execute:
   - 📊 Data Retrieval
   - 💡 Hypothesis Generation
   - 📈 Analysis
   - ✅ Validation
   - 🔮 Synthesis
   - 📝 Report Generation
4. View the final report and insights

## Example Questions

- "Why did revenue drop 15% last quarter compared to the previous quarter?"
- "Which territories are underperforming and why?"
- "What products are driving the most revenue growth?"
- "Analyze customer purchasing patterns and identify anomalies"
- "Compare Q3 vs Q4 performance by product category"

## Troubleshooting

### Agent Not Found Error

```
❌ FAILED Agent: RCA Orchestrator: Agent ID not found in AI Foundry
```

**Solution**: Verify the HTTP path is correct and the agent exists in your AI Foundry project.

### Connection Error

```
❌ FAILED AI Foundry Connection: Failed to connect
```

**Solution**: 
1. Check `AZURE_AI_PROJECT_CONNECTION_STRING` format
2. Run `az login` to refresh credentials
3. Verify network connectivity

### Timeout Error

```
Agent data_retrieval timed out after 120s
```

**Solution**: 
1. The agent prompt may be too complex
2. Try simplifying the question
3. Check AI Foundry for any service issues

## Architecture

```
User Question
      │
      ▼
┌─────────────────┐
│  ORCHESTRATOR   │ ← Coordinates all agents
└───────┬─────────┘
        │
        ├──→ DATA RETRIEVAL → Queries Databricks
        │
        ├──→ HYPOTHESIS GENERATOR → Creates testable hypotheses
        │
        ├──→ RCA ANALYST → Statistical analysis
        │
        ├──→ VALIDATOR → Quality checks
        │
        ├──→ INSIGHT SYNTHESIZER → Connects dots
        │
        └──→ REPORT GENERATOR → Executive summary
```

## Next Steps

1. **Add Tools**: Register SQL query tools for the RCA Analyst
2. **Connect Databricks**: Add Databricks SQL integration
3. **Deploy**: Deploy to Azure Container Apps
4. **Monitor**: Connect Application Insights for observability
