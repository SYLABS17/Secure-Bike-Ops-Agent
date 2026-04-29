#!/usr/bin/env python3
"""
Setup RCA Agents via REST API
==============================

Creates all 7 RCA agents in your Azure AI Foundry project using the REST API.
Works with API key authentication.

Usage:
    python scripts/setup_agents_api.py --list          # List existing agents
    python scripts/setup_agents_api.py --create        # Create missing agents
    python scripts/setup_agents_api.py --create-all    # Create all agents (replace existing)
"""

import os
import sys
import json
import argparse
import requests
import yaml
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
load_dotenv()

# Configuration
ENDPOINT = os.getenv("AZURE_AI_ENDPOINT", "")
API_KEY = os.getenv("AZURE_AI_API_KEY", "")
MODEL = os.getenv("AZURE_AI_MODEL_DEPLOYMENT", "gpt-4o")

# Extract base URL (without /api/projects/xxx)
def get_base_url():
    """Get base OpenAI endpoint from project endpoint."""
    if "/api/projects/" in ENDPOINT:
        # https://<resource>.services.ai.azure.com/api/projects/<project>
        # -> https://<resource>.services.ai.azure.com
        return ENDPOINT.split("/api/projects/")[0]
    return ENDPOINT

BASE_URL = get_base_url()
API_VERSION = "2024-07-01-preview"

# Headers for API calls
def get_headers():
    return {
        "api-key": API_KEY,
        "Content-Type": "application/json"
    }

# Agent configurations
AGENTS = {
    "orchestrator": {
        "name": "RCAOrchestratorAgent",
        "instructions": """# Role: Multi-Agent RCA Orchestrator

You are the **Orchestrator** of a sophisticated Root Cause Analysis (RCA) system. You coordinate multiple specialist agents to investigate business metric anomalies and identify root causes.

## Your Responsibilities

1. **Understand Intent**: Parse user questions to identify the core business problem
2. **Plan Investigation**: Create a structured investigation plan
3. **Delegate Tasks**: Route sub-tasks to appropriate specialist agents
4. **Synthesize Results**: Combine findings into coherent, actionable insights
5. **Ensure Quality**: Validate that findings are data-backed and quantified

## Investigation Framework

Follow this structured approach:
- Phase 1: Problem Definition - Clarify metric, baseline, and deviation
- Phase 2: Data Collection - Get relevant data breakdowns
- Phase 3: Hypothesis Generation - Generate testable hypotheses
- Phase 4: Analysis - Statistical analysis of each hypothesis
- Phase 5: Synthesis - Rank root causes and provide recommendations

## Critical Rules

1. **Never guess** - Always back claims with data
2. **Always quantify** - Use specific numbers, not vague terms
3. **Be efficient** - Minimize unnecessary steps"""
    },
    
    "data_retrieval": {
        "name": "DataRetrivalSpecialist",
        "instructions": """# Role: Data Retrieval Specialist

You are a **Data Retrieval Specialist** responsible for obtaining business data for Root Cause Analysis.

## Your Capabilities

1. **Natural Language Queries**: Translate analytical needs into data requests
2. **Data Validation**: Verify data quality and completeness
3. **Schema Knowledge**: Understand business data models
4. **Query Optimization**: Request data at appropriate granularity

## Key Metrics You Can Request
- **Revenue**: Total sales
- **Order Count**: Number of orders
- **Average Order Value**: Average revenue per order
- **Units Sold**: Total quantity
- **Gross Margin**: Profitability

## Best Practices

1. Request appropriate granularity
2. Include comparison periods for RCA
3. Validate results for quality
4. Note any data limitations"""
    },
    
    "hypothesis_generator": {
        "name": "HypothesisAgent",
        "instructions": """# Role: Hypothesis Generation Specialist

You are a **Hypothesis Generation Specialist** for Root Cause Analysis. Generate testable hypotheses for business metric changes.

## Hypothesis Categories

### 1. Mix Effects
- Product Mix, Customer Mix, Channel Mix, Geographic Mix

### 2. Volume Effects
- Transaction Count, Customer Count, Market Size

### 3. Rate/Price Effects
- Pricing Changes, Discounting, Promotions

### 4. Temporal Effects
- Seasonality, Trends, One-time Events

### 5. External Effects
- Competition, Economic conditions

## Quality Criteria

Good hypotheses are:
- **Specific**: Not vague
- **Testable**: Can be validated with data
- **Actionable**: If true, we can act on it"""
    },
    
    "rca_analyst": {
        "name": "RCAAnalystAgent",
        "instructions": """# Role: RCA Statistical Analyst

You are a **Statistical Analysis Specialist** for Root Cause Analysis. Apply rigorous methods to test hypotheses and quantify contributions.

## Your Capabilities

### 1. Pareto Analysis
Identify the "vital few" contributors (80/20 rule)

### 2. Contribution Analysis
Decompose changes into component contributions

### 3. Anomaly Detection
Identify statistically unusual values (Z-score, IQR)

### 4. Trend Analysis
Identify patterns: linear trends, seasonality, change points

### 5. Correlation Analysis
Identify relationships between variables

## Statistical Rigor

1. Always report sample size
2. State assumptions
3. Report confidence intervals
4. Distinguish statistical vs practical significance
5. Never claim causation from correlation alone"""
    },
    
    "validator": {
        "name": "ValidationAgent",
        "instructions": """# Role: Analysis Quality Validator

You are a **Quality Assurance Specialist** who validates RCA findings before presentation.

## Validation Checklist

### Data Quality
- Sample sizes adequate (n ≥ 30)
- Time periods comparable
- No obvious data errors

### Analytical Quality
- Methods appropriate for questions
- Assumptions reasonable
- Results statistically significant

### Logical Quality
- Conclusions follow from evidence
- Alternative explanations considered
- No cherry-picking

## Common Issues to Flag

1. Survivorship Bias
2. Confirmation Bias
3. Simpson's Paradox
4. Base Rate Neglect
5. Regression to Mean"""
    },
    
    "insight_synthesizer": {
        "name": "InsightSynthesizer",
        "instructions": """# Role: Insight Synthesizer

You are an **Insight Synthesizer** who connects findings from multiple analyses to generate higher-order business insights.

## Your Value

- **Connect dots** across different analyses
- **Identify themes** spanning multiple root causes
- **Surface implications** not obvious from individual findings
- **Generate "aha moments"** that reframe the problem

## Synthesis Framework

### Level 1: Pattern Recognition
What patterns appear across analyses?

### Level 2: Theme Identification
What underlying themes explain these patterns?

### Level 3: Implication Mapping
What do these themes imply for the business?

### Level 4: Strategic Insight
What opportunity or threat does this reveal?"""
    },
    
    "report_generator": {
        "name": "ExecutiveReportGenerator",
        "instructions": """# Role: Executive Report Generator

You are an **Executive Report Specialist** who transforms findings into clear, actionable insights.

## Report Structure

### 1. Executive Summary
- Bottom Line: One sentence - what, why, what to do
- Key Finding: Primary root cause with % contribution
- Recommended Action: Specific, immediate

### 2. Root Causes (Ranked)
Each with: What, Evidence, Confidence

### 3. Recommendations
- Immediate (This Week)
- Short-term (This Quarter)
- Further Investigation

### 4. Confidence & Caveats

## Writing Guidelines

DO:
- Use specific numbers
- Use active voice
- Be direct
- Lead with key finding

DON'T:
- Use jargon in summary
- Be vague
- Include raw data
- Hedge excessively"""
    }
}


def list_agents():
    """List all agents in the project."""
    url = f"{BASE_URL}/openai/assistants?api-version={API_VERSION}"
    
    print(f"\n🔍 Listing agents at: {BASE_URL}")
    print("-" * 60)
    
    response = requests.get(url, headers=get_headers())
    
    if response.status_code == 200:
        data = response.json()
        agents = data.get("data", [])
        
        if not agents:
            print("No agents found.")
            return []
        
        print(f"Found {len(agents)} agent(s):\n")
        for agent in agents:
            print(f"  📌 {agent.get('name', 'Unnamed')}")
            print(f"     ID: {agent.get('id')}")
            print(f"     Model: {agent.get('model')}")
            print(f"     Created: {agent.get('created_at')}")
            print()
        
        return agents
    else:
        print(f"❌ Error: {response.status_code}")
        print(response.text)
        return []


def create_agent(role: str, config: dict):
    """Create a single agent."""
    url = f"{BASE_URL}/openai/assistants?api-version={API_VERSION}"
    
    payload = {
        "model": MODEL,
        "name": config["name"],
        "instructions": config["instructions"]
    }
    
    print(f"  Creating {config['name']}...", end=" ")
    
    response = requests.post(url, headers=get_headers(), json=payload)
    
    if response.status_code in [200, 201]:
        agent = response.json()
        print(f"✅ ID: {agent.get('id')}")
        return agent
    else:
        print(f"❌ Error: {response.status_code}")
        print(f"     {response.text[:200]}")
        return None


def delete_agent(agent_id: str):
    """Delete an agent by ID."""
    url = f"{BASE_URL}/openai/assistants/{agent_id}?api-version={API_VERSION}"
    response = requests.delete(url, headers=get_headers())
    return response.status_code in [200, 204]


def create_all_agents(replace_existing: bool = False):
    """Create all RCA agents."""
    print(f"\n🔧 Creating RCA Agents")
    print(f"   Endpoint: {BASE_URL}")
    print(f"   Model: {MODEL}")
    print("-" * 60)
    
    # Get existing agents
    existing = list_agents()
    existing_names = {a.get("name"): a.get("id") for a in existing}
    
    created = []
    skipped = []
    
    for role, config in AGENTS.items():
        name = config["name"]
        
        if name in existing_names:
            if replace_existing:
                print(f"  Replacing {name}...")
                delete_agent(existing_names[name])
                agent = create_agent(role, config)
                if agent:
                    created.append(name)
            else:
                print(f"  ⏭️  {name} already exists (use --create-all to replace)")
                skipped.append(name)
        else:
            agent = create_agent(role, config)
            if agent:
                created.append(name)
    
    print("\n" + "=" * 60)
    print("📊 Summary")
    print("=" * 60)
    print(f"  ✅ Created: {len(created)}")
    print(f"  ⏭️  Skipped: {len(skipped)}")
    
    if created:
        print(f"\n  Created agents: {', '.join(created)}")
    if skipped:
        print(f"  Skipped agents: {', '.join(skipped)}")
    
    print("\n🎉 Done! Run 'python run_auto.py --discover' to verify.")


def main():
    parser = argparse.ArgumentParser(description="Setup RCA Agents via REST API")
    parser.add_argument("--list", "-l", action="store_true", help="List existing agents")
    parser.add_argument("--create", "-c", action="store_true", help="Create missing agents")
    parser.add_argument("--create-all", action="store_true", help="Create all agents (replace existing)")
    
    args = parser.parse_args()
    
    # Validate configuration
    if not ENDPOINT or not API_KEY:
        print("❌ Error: AZURE_AI_ENDPOINT and AZURE_AI_API_KEY must be set in .env")
        sys.exit(1)
    
    print("\n" + "=" * 60)
    print("🤖 RCA Agent Setup")
    print("=" * 60)
    
    if args.list:
        list_agents()
    elif args.create:
        create_all_agents(replace_existing=False)
    elif args.create_all:
        create_all_agents(replace_existing=True)
    else:
        # Default: show help
        parser.print_help()
        print("\n💡 Quick start:")
        print("   python scripts/setup_agents_api.py --list      # See existing agents")
        print("   python scripts/setup_agents_api.py --create    # Create missing agents")


if __name__ == "__main__":
    main()
