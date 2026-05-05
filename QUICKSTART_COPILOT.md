# AI Analysis Copilot - Quick Start Guide

## 🤖 Overview

The AI Analysis Copilot provides a modern, chat-style interface for intelligent root cause analysis with integrated research and knowledge graph capabilities.

### Features

- **🔍 RCA Agent** - AI-powered root cause analysis using Azure AI Foundry
- **📚 Deep Research** - Comprehensive knowledge discovery and literature search
- **🕸️ Grafiti Knowledge** - Graph-based knowledge management and relationship mapping
- **📁 SharePoint** (Coming Soon) - Enterprise document workflow integration

## 🚀 Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Environment

Copy the example environment file and configure your settings:

```bash
cp .env.example .env
```

**Required for RCA Agent:**
```env
AZURE_AI_PROJECT_CONNECTION_STRING=your_connection_string
DATABRICKS_SERVER_HOSTNAME=your-workspace-host.azuredatabricks.net
DATABRICKS_HTTP_PATH=/sql/1.0/warehouses/your-warehouse-id
DATABRICKS_TOKEN=your_databricks_token
DATABRICKS_CATALOG=main
DATABRICKS_SCHEMA=rca_demo
DATABRICKS_TABLE_PREFIX=adventureworks_
```

**Optional for Deep Research:**
```env
DEEP_RESEARCH_API_KEY=your_api_key  # Or uses OPENAI_API_KEY
```

**Optional for Grafiti:**
```env
GRAFITI_ENDPOINT=your_endpoint
GRAFITI_API_KEY=your_api_key
```

### 3. Run the Application

```bash
streamlit run app_copilot.py
```

The application will open in your browser at `http://localhost:8501`

## 💬 Using the Copilot

### Integration Toggles

In the sidebar, you'll find checkboxes to enable/disable each integration:

- ☑️ **RCA Agent** - Enable root cause analysis (default: ON)
- ☐ **Deep Research** - Enable AI research capabilities
- ☐ **Grafiti Knowledge** - Enable knowledge graph building
- ☐ **SharePoint** - Enterprise workflows (coming soon)

### Asking Questions

Simply type your question in the chat input. Examples:

- *"Why did revenue drop 15% last month?"*
- *"What's causing the increase in customer churn?"*
- *"Analyze the conversion rate decline in EMEA region"*

### Quick Actions

Use the quick action buttons for common tasks:

- **🔍 Analyze Metrics** - Start a metric analysis
- **📊 Generate Report** - Create a comprehensive report
- **🕸️ Map Relationships** - Build a knowledge graph
- **📚 Research Context** - Find relevant documentation

### Results Panel

Results appear in the right panel with tabs for:

- **🎯 Root Causes** - Ranked causes with impact percentages
- **💡 Insights** - Key findings and patterns
- **📝 Recommendations** - Actionable suggestions
- **🕸️ Knowledge Graph** - Visual relationship map

### Source Filter Buttons

After running a query, use the **Filter Results by Source** buttons to view results from specific integrations:

- **🌐 All Sources** - Shows combined results from all active integrations
- **🔍 RCA Agent** - Shows only root cause analysis results
- **📚 Deep Research** - Shows only research findings and sources
- **🕸️ Grafiti** - Shows only knowledge graph entities and facts

This makes it easy to focus on insights from a specific tool or compare results across sources.

## 🔌 External Service Integration

### Starting Deep Research Service

If you have the DeepResearch project at `c:\DeepResearch`:

```bash
cd c:\DeepResearch\backend
python main.py
```

The service runs at `http://localhost:8001` by default.

### Starting Grafiti Service

If you have the Grafiti project at `c:\Grafiti`:

```bash
cd c:\Grafiti\src
python main.py
```

The service runs at `http://localhost:8002` by default.

### Custom Endpoints

Set custom URLs via environment variables:

```env
DEEP_RESEARCH_URL=http://localhost:8001
GRAFITI_URL=http://localhost:8002
```

## ⚙️ Configuration Options

### Analysis Settings

In the sidebar under **Settings > Analysis Options**:

| Setting | Description | Default |
|---------|-------------|---------|
| Max Hypotheses | Number of hypotheses to generate | 10 |
| Confidence Threshold | Minimum confidence for results | 0.7 |
| Enable Streaming | Stream results as they arrive | ✓ |
| Auto-trigger Research | Run research after RCA completes | ✗ |

## 🔌 Integration Details

### RCA Agent

The RCA Agent performs multi-step root cause analysis:

1. **Data Retrieval** - Queries your Databricks SQL for relevant data
2. **Hypothesis Generation** - Creates testable hypotheses
3. **Analysis** - Tests hypotheses against data
4. **Reporting** - Produces ranked root causes

### Deep Research

The Deep Research integration provides:

- Multi-source literature search
- Knowledge synthesis from web and academic sources
- Citation tracking
- Context enrichment for RCA findings

### Grafiti Knowledge Graph

Grafiti builds and maintains knowledge graphs:

- **Entity Extraction** - Identifies metrics, dimensions, causes
- **Relationship Mapping** - Connects related concepts
- **Temporal Tracking** - Maintains history of findings
- **Visual Export** - D3.js-compatible visualization data

### SharePoint (Future)

Planned capabilities:

- Document search and retrieval
- Workflow automation triggers
- Team collaboration integration
- Report publishing

## 🎨 Customization

### Themes

The Copilot uses a dark theme optimized for extended analysis sessions. Colors follow a purple/blue gradient scheme.

### Custom CSS

Modify the CSS in `app_copilot.py` to customize:

- Color schemes (search for `:root` variables)
- Message bubble styles
- Integration card appearance
- Phase tracker design

## 🐛 Troubleshooting

### Common Issues

**"RCA Agent not configured"**
- Ensure `AZURE_AI_PROJECT_CONNECTION_STRING` is set
- Verify Databricks workspace and HTTP paths

**"Research not available"**
- Check if `DEEP_RESEARCH_API_KEY` or `OPENAI_API_KEY` is set
- Ensure the integration is enabled in the sidebar

**"Knowledge graph empty"**
- Run an RCA analysis first to populate the graph
- Enable Grafiti in the integration toggles

### Getting Help

1. Check the sidebar **Status** section for configuration status
2. Review console output for detailed error messages
3. Enable debug logging in settings

## 📁 File Structure

```
rca-agent/
├── app_copilot.py          # Main Copilot UI
├── src/
│   └── integrations/
│       ├── __init__.py
│       ├── unified_orchestrator.py  # Coordinates all integrations
│       ├── deep_research.py         # Deep Research agent
│       ├── grafiti_agent.py         # Grafiti knowledge graph
│       └── sharepoint_agent.py      # SharePoint (placeholder)
```

## 🔜 Roadmap

- [ ] Full SharePoint integration
- [ ] Real-time collaboration
- [ ] Export to PowerPoint
- [ ] Custom integration plugins
- [ ] Advanced graph visualizations

---

**Happy Analyzing! 🚀**
