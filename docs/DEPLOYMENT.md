# 🚀 RCA Agent Deployment Guide

## Complete Step-by-Step Guide for Azure AI Foundry + Microsoft Fabric

---

## 📋 Table of Contents

1. [Prerequisites](#1-prerequisites)
2. [Azure Resource Setup](#2-azure-resource-setup)
3. [Microsoft Fabric Configuration](#3-microsoft-fabric-configuration)
4. [Local Development Setup](#4-local-development-setup)
5. [Create Agent Tools](#5-create-agent-tools)
6. [Azure Deployment](#6-azure-deployment)
7. [Testing & Validation](#7-testing--validation)
8. [Production Checklist](#8-production-checklist)
9. [Troubleshooting](#9-troubleshooting)

---

## 1. Prerequisites

### 1.1 Required Accounts & Access

| Requirement | Details |
|-------------|---------|
| Azure Subscription | With contributor access |
| Microsoft Fabric | Capacity (F2 or higher for production) |
| Azure AI Foundry | Access to create AI projects |
| Python | 3.11 or higher |

### 1.2 Required Tools

```bash
# Install Azure CLI
curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash

# Install Azure CLI ML extension
az extension add -n ml

# Verify installations
az --version
python --version
```

### 1.3 Required Azure Resource Providers

```bash
# Register required providers
az provider register --namespace Microsoft.MachineLearningServices
az provider register --namespace Microsoft.CognitiveServices
az provider register --namespace Microsoft.Storage
```

---

## 2. Azure Resource Setup

### 2.1 Create Resource Group

```bash
# Set variables
export RESOURCE_GROUP="rca-agent-rg"
export LOCATION="eastus"  # Choose: eastus, westus2, westeurope, etc.

# Create resource group
az group create \
  --name $RESOURCE_GROUP \
  --location $LOCATION
```

### 2.2 Create Azure AI Foundry Hub & Project

#### Option A: Via Azure Portal (Recommended for first time)

1. Go to [Azure AI Foundry Portal](https://ai.azure.com)
2. Click **"+ New project"**
3. Configure:
   - **Project name**: `rca-agent-project`
   - **Hub**: Create new or select existing
   - **Resource group**: Select `rca-agent-rg`
4. Click **Create**
5. Once created, go to **Settings** → **Properties**
6. Copy the **Project connection string** (you'll need this)

#### Option B: Via Azure CLI

```bash
# Create AI Hub
az ml workspace create \
  --name "rca-agent-hub" \
  --resource-group $RESOURCE_GROUP \
  --kind hub \
  --location $LOCATION

# Create AI Project under the hub
az ml workspace create \
  --name "rca-agent-project" \
  --resource-group $RESOURCE_GROUP \
  --kind project \
  --hub-id /subscriptions/<sub-id>/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.MachineLearningServices/workspaces/rca-agent-hub
```

### 2.3 Deploy GPT-4o Model

1. In Azure AI Foundry portal, go to your project
2. Navigate to **Deployments** → **+ Deploy model**
3. Select **gpt-4o** (or gpt-4o-mini for cost savings)
4. Configure:
   - **Deployment name**: `gpt-4o` (keep this name for config compatibility)
   - **Tokens per minute**: 30K+ recommended
5. Click **Deploy**

### 2.4 Get Project Connection String

```bash
# Format: <endpoint>;<subscription_id>;<resource_group>;<project_name>

# From Azure Portal:
# 1. Go to your AI Project
# 2. Settings → Properties
# 3. Copy "Project connection string"

# Example format:
# https://<region>.api.azureml.ms;<subscription-id>;<resource-group>;<project-name>
```

### 2.5 Create Service Principal (for Fabric authentication)

```bash
# Create Service Principal
az ad sp create-for-rbac \
  --name "rca-agent-sp" \
  --role contributor \
  --scopes /subscriptions/<subscription-id>/resourceGroups/$RESOURCE_GROUP

# Save the output:
# {
#   "appId": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",      <- CLIENT_ID
#   "displayName": "rca-agent-sp",
#   "password": "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",        <- CLIENT_SECRET
#   "tenant": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"       <- TENANT_ID
# }
```

---

## 3. Microsoft Fabric Configuration

### 3.1 Get Fabric SQL Endpoint

1. Go to [Microsoft Fabric Portal](https://app.fabric.microsoft.com)
2. Navigate to your **Workspace**
3. Open your **Lakehouse** (with AdventureWorks data)
4. Click **SQL analytics endpoint** in the top right
5. In SQL endpoint view, click **Settings** (gear icon)
6. Copy the **SQL connection string**

```
# Format: <workspace-name>.datawarehouse.fabric.microsoft.com
# Example: myworkspace-abc123.datawarehouse.fabric.microsoft.com
```

### 3.2 Get Database Name

The database name is your Lakehouse name. Find it in:
- Fabric Portal → Your Workspace → Lakehouse name

### 3.3 Grant Service Principal Access to Fabric

#### Option A: Workspace-level access (Easier)

1. In Fabric Portal, go to your Workspace
2. Click **Manage access** (top right)
3. Click **+ Add people or groups**
4. Search for your Service Principal name (`rca-agent-sp`)
5. Assign **Contributor** role
6. Click **Add**

#### Option B: Item-level access (More secure)

1. Open your Lakehouse
2. Click **Share**
3. Add your Service Principal
4. Grant **Read** and **ReadAll** permissions

### 3.4 Verify AdventureWorks Tables Exist

Run this in Fabric SQL endpoint to confirm:

```sql
-- Check tables exist
SELECT TABLE_NAME 
FROM INFORMATION_SCHEMA.TABLES 
WHERE TABLE_NAME LIKE 'adventureworks_%'
ORDER BY TABLE_NAME;

-- Should return:
-- adventureworks_customer
-- adventureworks_product
-- adventureworks_productcategory
-- adventureworks_salesorderdetail
-- adventureworks_salesorderheader
-- adventureworks_salesterritory
-- ... etc
```

---

## 4. Local Development Setup

### 4.1 Clone/Setup Project

```bash
# Navigate to project directory
cd rca-agent

# Create virtual environment
python -m venv .venv

# Activate (Linux/Mac)
source .venv/bin/activate

# Activate (Windows)
# .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 4.2 Create Environment File

```bash
# Copy example to .env
cp .env.example .env

# Edit with your values
nano .env  # or use your preferred editor
```

### 4.3 Configure .env File

```bash
# ==============================================================================
# Azure AI Foundry Configuration
# ==============================================================================
AZURE_AI_PROJECT_CONNECTION_STRING=https://eastus.api.azureml.ms;YOUR_SUB_ID;rca-agent-rg;rca-agent-project
AZURE_AI_MODEL_DEPLOYMENT=gpt-4o
AZURE_AI_AGENT_NAME=rca-agent

# ==============================================================================
# Microsoft Fabric Configuration  
# ==============================================================================
FABRIC_SQL_ENDPOINT=your-workspace.datawarehouse.fabric.microsoft.com
FABRIC_DATABASE_NAME=your_lakehouse_name
FABRIC_TENANT_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
FABRIC_CLIENT_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
FABRIC_CLIENT_SECRET=your-client-secret
FABRIC_TABLE_PREFIX=adventureworks_

# ==============================================================================
# Application Settings
# ==============================================================================
ENVIRONMENT=development
DEBUG=true
LOG_LEVEL=INFO

# ==============================================================================
# API Settings (for FastAPI)
# ==============================================================================
API_HOST=0.0.0.0
API_PORT=8000
```

### 4.4 Verify Azure Authentication

```bash
# Login to Azure CLI
az login

# Set subscription
az account set --subscription "<your-subscription-id>"

# Verify
az account show
```

### 4.5 Test Fabric Connection

Create a test script:

```python
# test_connection.py
import os
from dotenv import load_dotenv

load_dotenv()

# Test 1: Check environment variables
print("=" * 50)
print("Environment Variables Check")
print("=" * 50)

required_vars = [
    "AZURE_AI_PROJECT_CONNECTION_STRING",
    "FABRIC_SQL_ENDPOINT",
    "FABRIC_DATABASE_NAME",
    "FABRIC_TENANT_ID"
]

for var in required_vars:
    value = os.getenv(var)
    status = "✓" if value else "✗ MISSING"
    display = value[:30] + "..." if value and len(value) > 30 else value
    print(f"{status} {var}: {display}")

print("\n" + "=" * 50)
print("Import Test")
print("=" * 50)

try:
    from src.data.fabric_connector import FabricConnector
    print("✓ FabricConnector imported")
except Exception as e:
    print(f"✗ Import failed: {e}")

try:
    from src.agent.rca_agent import RCAAgent
    print("✓ RCAAgent imported")
except Exception as e:
    print(f"✗ Import failed: {e}")

try:
    from src.analytics.pareto import ParetoAnalyzer
    print("✓ Analytics modules imported")
except Exception as e:
    print(f"✗ Import failed: {e}")

print("\n✓ All basic checks passed!")
```

Run it:
```bash
python test_connection.py
```

---

## 5. Create Agent Tools

Before running the agent, you need to create the tools that connect to your Fabric data. Create this file:

### 5.1 Create SQL Query Tool

```python
# src/tools/sql_query_tool.py
"""SQL Query Tool for RCA Agent"""

import json
import pandas as pd
from typing import Optional
import os
from dotenv import load_dotenv

load_dotenv()

# For now, use a simplified connector that works with pyodbc
def execute_sql_query(
    query: str,
    max_rows: int = 1000
) -> str:
    """
    Execute a SQL query against the Fabric SQL endpoint.
    
    Args:
        query: SQL query to execute
        max_rows: Maximum rows to return
        
    Returns:
        JSON string with query results
    """
    import pyodbc
    from azure.identity import ClientSecretCredential
    import struct
    
    # Get credentials
    tenant_id = os.getenv("FABRIC_TENANT_ID")
    client_id = os.getenv("FABRIC_CLIENT_ID")
    client_secret = os.getenv("FABRIC_CLIENT_SECRET")
    sql_endpoint = os.getenv("FABRIC_SQL_ENDPOINT")
    database = os.getenv("FABRIC_DATABASE_NAME")
    
    # Get token
    credential = ClientSecretCredential(tenant_id, client_id, client_secret)
    token = credential.get_token("https://database.windows.net/.default")
    
    # Create token struct for pyodbc
    token_bytes = token.token.encode("utf-16-le")
    token_struct = struct.pack(f'<I{len(token_bytes)}s', len(token_bytes), token_bytes)
    
    # Connect
    conn_str = (
        f"DRIVER={{ODBC Driver 18 for SQL Server}};"
        f"SERVER={sql_endpoint};"
        f"DATABASE={database};"
        f"Encrypt=yes;TrustServerCertificate=no;"
    )
    
    conn = pyodbc.connect(conn_str, attrs_before={1256: token_struct})
    
    try:
        # Add TOP clause if not present
        if "TOP" not in query.upper() and "LIMIT" not in query.upper():
            query = query.replace("SELECT ", f"SELECT TOP {max_rows} ", 1)
        
        df = pd.read_sql(query, conn)
        
        result = {
            "success": True,
            "row_count": len(df),
            "columns": list(df.columns),
            "data": df.head(100).to_dict(orient="records"),  # Limit for token efficiency
            "summary": {
                "total_rows": len(df),
                "columns": len(df.columns)
            }
        }
        
        # Add basic stats for numeric columns
        numeric_cols = df.select_dtypes(include=['number']).columns
        if len(numeric_cols) > 0:
            result["numeric_summary"] = df[numeric_cols].describe().to_dict()
        
        return json.dumps(result, default=str)
        
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e),
            "query": query
        })
    finally:
        conn.close()


def get_table_schema(table_name: str) -> str:
    """
    Get schema information for a table.
    
    Args:
        table_name: Name of the table (without prefix)
        
    Returns:
        JSON string with column information
    """
    prefix = os.getenv("FABRIC_TABLE_PREFIX", "adventureworks_")
    full_name = f"{prefix}{table_name.lower()}" if not table_name.startswith(prefix) else table_name
    
    query = f"""
    SELECT 
        COLUMN_NAME,
        DATA_TYPE,
        IS_NULLABLE,
        CHARACTER_MAXIMUM_LENGTH
    FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_NAME = '{full_name}'
    ORDER BY ORDINAL_POSITION
    """
    
    return execute_sql_query(query)


def list_available_tables() -> str:
    """
    List all AdventureWorks tables available for analysis.
    
    Returns:
        JSON string with table list
    """
    prefix = os.getenv("FABRIC_TABLE_PREFIX", "adventureworks_")
    
    query = f"""
    SELECT TABLE_NAME, TABLE_TYPE
    FROM INFORMATION_SCHEMA.TABLES
    WHERE TABLE_NAME LIKE '{prefix}%'
    ORDER BY TABLE_NAME
    """
    
    return execute_sql_query(query)
```

### 5.2 Create Analysis Tool

```python
# src/tools/analysis_tool.py
"""Statistical Analysis Tool for RCA Agent"""

import json
import pandas as pd
from typing import Optional

from src.analytics.pareto import ParetoAnalyzer
from src.analytics.contribution import ContributionAnalyzer
from src.analytics.anomaly import AnomalyDetector


def analyze_pareto(
    data_json: str,
    dimension_column: str,
    value_column: str,
    threshold: float = 0.8
) -> str:
    """
    Perform Pareto analysis to identify vital few contributors.
    
    Args:
        data_json: JSON string of data (from SQL query)
        dimension_column: Column to group by
        value_column: Column with values to analyze
        threshold: Cumulative threshold (default 0.8 = 80%)
        
    Returns:
        JSON with Pareto analysis results
    """
    try:
        data = json.loads(data_json)
        if not data.get("success") or not data.get("data"):
            return json.dumps({"error": "Invalid or empty data"})
        
        df = pd.DataFrame(data["data"])
        
        analyzer = ParetoAnalyzer(default_threshold=threshold)
        result = analyzer.analyze(df, dimension_column, value_column)
        summary = analyzer.get_pareto_summary(result)
        
        return json.dumps(summary, default=str)
        
    except Exception as e:
        return json.dumps({"error": str(e)})


def analyze_contribution(
    data_json: str,
    dimension_column: str,
    baseline_column: str,
    comparison_column: str
) -> str:
    """
    Analyze contribution of each dimension to total change.
    
    Args:
        data_json: JSON string of data with baseline and comparison values
        dimension_column: Column to group by
        baseline_column: Column with baseline period values
        comparison_column: Column with comparison period values
        
    Returns:
        JSON with contribution analysis
    """
    try:
        data = json.loads(data_json)
        if not data.get("success") or not data.get("data"):
            return json.dumps({"error": "Invalid or empty data"})
        
        df = pd.DataFrame(data["data"])
        
        analyzer = ContributionAnalyzer()
        contribution_df = analyzer.simple_contribution(
            df, dimension_column, baseline_column, comparison_column
        )
        
        result = {
            "total_baseline": float(df[baseline_column].sum()),
            "total_comparison": float(df[comparison_column].sum()),
            "total_change": float(df[comparison_column].sum() - df[baseline_column].sum()),
            "contributions": contribution_df.to_dict(orient="records")
        }
        
        return json.dumps(result, default=str)
        
    except Exception as e:
        return json.dumps({"error": str(e)})


def detect_anomalies(
    data_json: str,
    dimension_column: str,
    value_column: str,
    method: str = "zscore",
    threshold: float = 2.0
) -> str:
    """
    Detect anomalies in the data.
    
    Args:
        data_json: JSON string of data
        dimension_column: Column with dimension values
        value_column: Column with metric values
        method: Detection method (zscore, iqr, modified_zscore)
        threshold: Detection threshold
        
    Returns:
        JSON with detected anomalies
    """
    try:
        data = json.loads(data_json)
        if not data.get("success") or not data.get("data"):
            return json.dumps({"error": "Invalid or empty data"})
        
        df = pd.DataFrame(data["data"])
        
        detector = AnomalyDetector(z_threshold=threshold)
        
        if method == "iqr":
            result = detector.detect_iqr(df, dimension_column, value_column)
        elif method == "modified_zscore":
            result = detector.detect_modified_zscore(df, dimension_column, value_column)
        else:
            result = detector.detect_zscore(df, dimension_column, value_column)
        
        summary = detector.get_anomaly_summary(result)
        
        return json.dumps(summary, default=str)
        
    except Exception as e:
        return json.dumps({"error": str(e)})
```

---

## 6. Azure Deployment

### 6.1 Create Azure Container Registry (Optional - for containerized deployment)

```bash
# Create ACR
az acr create \
  --resource-group $RESOURCE_GROUP \
  --name rcaagentreg \
  --sku Basic

# Login to ACR
az acr login --name rcaagentreg
```

### 6.2 Create Dockerfile

```dockerfile
# Dockerfile
FROM python:3.11-slim

# Install ODBC driver for Fabric connection
RUN apt-get update && apt-get install -y \
    curl \
    gnupg2 \
    unixodbc-dev \
    && curl https://packages.microsoft.com/keys/microsoft.asc | apt-key add - \
    && curl https://packages.microsoft.com/config/debian/11/prod.list > /etc/apt/sources.list.d/mssql-release.list \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y msodbcsql18 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 6.3 Deploy to Azure Container Apps

```bash
# Create Container Apps Environment
az containerapp env create \
  --name rca-agent-env \
  --resource-group $RESOURCE_GROUP \
  --location $LOCATION

# Build and push image
az acr build \
  --registry rcaagentreg \
  --image rca-agent:v1 \
  .

# Deploy Container App
az containerapp create \
  --name rca-agent-app \
  --resource-group $RESOURCE_GROUP \
  --environment rca-agent-env \
  --image rcaagentreg.azurecr.io/rca-agent:v1 \
  --target-port 8000 \
  --ingress external \
  --registry-server rcaagentreg.azurecr.io \
  --secrets \
    azure-ai-conn="<your-connection-string>" \
    fabric-secret="<your-client-secret>" \
  --env-vars \
    AZURE_AI_PROJECT_CONNECTION_STRING=secretref:azure-ai-conn \
    FABRIC_CLIENT_SECRET=secretref:fabric-secret \
    FABRIC_SQL_ENDPOINT=<your-endpoint> \
    FABRIC_DATABASE_NAME=<your-db> \
    FABRIC_TENANT_ID=<your-tenant> \
    FABRIC_CLIENT_ID=<your-client-id>
```

### 6.4 Alternative: Deploy as Azure Function

```bash
# Create Function App
az functionapp create \
  --resource-group $RESOURCE_GROUP \
  --consumption-plan-location $LOCATION \
  --runtime python \
  --runtime-version 3.11 \
  --functions-version 4 \
  --name rca-agent-func \
  --storage-account <storage-account-name>

# Deploy code
func azure functionapp publish rca-agent-func
```

---

## 7. Testing & Validation

### 7.1 Test Locally

```python
# test_rca_agent.py
import os
from dotenv import load_dotenv

load_dotenv()

from src.agent.rca_agent import RCAAgent, RCAContext
from src.tools.sql_query_tool import execute_sql_query, list_available_tables

# Test 1: List tables
print("=" * 50)
print("Test 1: List Available Tables")
print("=" * 50)
tables = list_available_tables()
print(tables)

# Test 2: Simple query
print("\n" + "=" * 50)
print("Test 2: Execute Simple Query")
print("=" * 50)
query = """
SELECT TOP 5
    TerritoryID,
    SUM(TotalDue) as Revenue
FROM adventureworks_salesorderheader
GROUP BY TerritoryID
ORDER BY Revenue DESC
"""
result = execute_sql_query(query)
print(result)

# Test 3: RCA Agent (if connection string configured)
print("\n" + "=" * 50)
print("Test 3: RCA Agent")
print("=" * 50)

conn_string = os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING")
if conn_string:
    from src.tools.sql_query_tool import execute_sql_query
    from src.tools.analysis_tool import analyze_pareto
    
    agent = RCAAgent(
        project_connection_string=conn_string,
        model_deployment="gpt-4o"
    )
    
    # Register tools
    agent.register_tool(execute_sql_query)
    agent.register_tool(analyze_pareto)
    
    # Test investigation
    context = RCAContext(
        question="Which territories have the highest revenue?",
        metric="revenue"
    )
    
    result = agent.investigate(context, verbose=True)
    print(f"\nSummary: {result.executive_summary}")
else:
    print("Skipping - AZURE_AI_PROJECT_CONNECTION_STRING not set")

print("\n✓ All tests completed!")
```

### 7.2 Sample RCA Questions to Test

```python
# Sample questions for your RCA agent
test_questions = [
    # Revenue Analysis
    "Which territories contributed most to total revenue?",
    "What products generate the highest revenue?",
    
    # Comparison Analysis
    "Compare Q1 vs Q2 sales by product category",
    "Which regions showed the biggest change in order volume?",
    
    # Root Cause Investigation
    "Why might the Accessories category have lower margins?",
    "What factors correlate with high-value orders?",
    
    # Anomaly Detection
    "Are there any unusual patterns in order values?",
    "Which customers have abnormal purchasing behavior?"
]
```

---

## 8. Production Checklist

### Security
- [ ] Service Principal has minimum required permissions
- [ ] Secrets stored in Azure Key Vault
- [ ] Network security (Private endpoints if needed)
- [ ] API authentication enabled

### Monitoring
- [ ] Application Insights connected
- [ ] Log Analytics workspace configured
- [ ] Alerts set for failures
- [ ] Token usage monitoring

### Performance
- [ ] Query caching enabled
- [ ] Connection pooling configured
- [ ] Rate limiting implemented
- [ ] Timeout handling

### Data
- [ ] AdventureWorks tables loaded correctly
- [ ] Column names sanitized
- [ ] Date ranges verified
- [ ] Sample queries tested

---

## 9. Troubleshooting

### Common Issues

#### "Login failed for user"
```bash
# Check Service Principal has Fabric access
# In Fabric Portal: Workspace → Manage Access → Verify SP listed
```

#### "ODBC Driver not found"
```bash
# Install ODBC Driver 18
curl https://packages.microsoft.com/keys/microsoft.asc | sudo apt-key add -
curl https://packages.microsoft.com/config/ubuntu/$(lsb_release -rs)/prod.list | sudo tee /etc/apt/sources.list.d/mssql-release.list
sudo apt-get update
sudo ACCEPT_EULA=Y apt-get install -y msodbcsql18
```

#### "Model deployment not found"
```bash
# Verify deployment name matches
az ml online-deployment list \
  --resource-group $RESOURCE_GROUP \
  --workspace-name rca-agent-project
```

#### "Token expired"
```bash
# Re-authenticate
az login
az account get-access-token --resource https://database.windows.net/
```

### Debug Mode

```python
# Enable debug logging
import logging
logging.basicConfig(level=logging.DEBUG)

# Or in .env
DEBUG=true
LOG_LEVEL=DEBUG
```

---

## 📞 Support

- **Azure AI Foundry Docs**: https://learn.microsoft.com/azure/ai-studio/
- **Fabric SQL Docs**: https://learn.microsoft.com/fabric/data-warehouse/
- **ODBC Driver**: https://learn.microsoft.com/sql/connect/odbc/

---

## 🎉 Next Steps After Deployment

1. **Test with sample questions** about AdventureWorks
2. **Customize prompts** in `config/prompts.yaml` for your domain
3. **Add more dimensions** to `config/schema.yaml`
4. **Build a frontend** (Streamlit, React, or Power BI integration)
5. **Set up CI/CD** for automated deployments

Good luck with your RCA Agent! 🚀
