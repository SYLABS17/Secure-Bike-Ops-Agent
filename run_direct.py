#!/usr/bin/env python3
"""
Direct RCA Runner - No Auto-Discovery
======================================

Uses your configuration directly without trying to discover anything.
"""

import asyncio
import os
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
load_dotenv()

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import MessageRole, RunStatus
from azure.identity import DefaultAzureCredential


def get_client():
    """Create AI Project Client from environment variables."""
    endpoint = os.getenv("AZURE_AI_ENDPOINT", "")
    subscription_id = os.getenv("AZURE_AI_SUBSCRIPTION_ID", "")
    resource_group = os.getenv("AZURE_AI_RESOURCE_GROUP", "")
    project_name = os.getenv("AZURE_AI_PROJECT_NAME", "")

    missing = [
        name for name, value in {
            "AZURE_AI_ENDPOINT": endpoint,
            "AZURE_AI_SUBSCRIPTION_ID": subscription_id,
            "AZURE_AI_RESOURCE_GROUP": resource_group,
            "AZURE_AI_PROJECT_NAME": project_name,
        }.items() if not value
    ]
    if missing:
        raise EnvironmentError(f"Missing required environment variables: {', '.join(missing)}")
    
    print(f"📌 Endpoint: {endpoint}")
    print(f"📌 Subscription: {subscription_id[:8]}...{subscription_id[-4:]}")
    print(f"📌 Resource Group: {resource_group}")
    print(f"📌 Project: {project_name}")
    
    credential = DefaultAzureCredential()
    
    client = AIProjectClient(
        endpoint=endpoint,
        subscription_id=subscription_id,
        resource_group_name=resource_group,
        project_name=project_name,
        credential=credential
    )
    
    return client


def list_agents(client):
    """List all agents in the project."""
    print("\n🤖 Listing Agents...")
    try:
        agents = client.agents.list_agents()
        if agents.data:
            for agent in agents.data:
                print(f"   • {agent.name} ({agent.id})")
            return agents.data
        else:
            print("   No agents found")
            return []
    except Exception as e:
        print(f"   ❌ Error listing agents: {e}")
        return []


def create_agent(client, name: str, instructions: str, model: str = "gpt-4o"):
    """Create a new agent."""
    print(f"\n🔧 Creating agent: {name}...")
    try:
        agent = client.agents.create_agent(
            model=model,
            name=name,
            instructions=instructions
        )
        print(f"   ✅ Created: {agent.id}")
        return agent
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return None


async def chat_with_agent(client, agent_id: str, message: str):
    """Send a message to an agent and get response."""
    print(f"\n💬 Chatting with agent...")
    print(f"   Message: {message[:100]}...")
    
    try:
        # Create thread
        thread = client.agents.create_thread()
        print(f"   Thread: {thread.id}")
        
        # Send message
        client.agents.create_message(
            thread_id=thread.id,
            role=MessageRole.USER,
            content=message
        )
        
        # Run
        run = client.agents.create_run(
            thread_id=thread.id,
            agent_id=agent_id
        )
        
        # Wait for completion
        print("   Waiting for response...", end="", flush=True)
        while run.status in [RunStatus.QUEUED, RunStatus.IN_PROGRESS]:
            await asyncio.sleep(1)
            print(".", end="", flush=True)
            run = client.agents.get_run(thread_id=thread.id, run_id=run.id)
        print()
        
        # Get response
        if run.status == RunStatus.COMPLETED:
            messages = client.agents.list_messages(thread_id=thread.id)
            for msg in messages.data:
                if msg.role == MessageRole.ASSISTANT:
                    response = msg.content[0].text.value
                    print(f"\n📝 Response:\n{response}")
                    
                    # Cleanup
                    client.agents.delete_thread(thread.id)
                    return response
        else:
            print(f"   ❌ Run failed: {run.status}")
            return None
            
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return None


async def main():
    print("\n" + "="*60)
    print("🔍 Direct RCA Agent Runner")
    print("="*60)
    
    # Get client
    print("\n📡 Connecting to Azure AI...")
    try:
        client = get_client()
        print("   ✅ Connected!")
    except Exception as e:
        print(f"   ❌ Connection failed: {e}")
        sys.exit(1)
    
    # List existing agents
    agents = list_agents(client)
    
    # Menu
    while True:
        print("\n" + "-"*40)
        print("Choose an action:")
        print("  1. List agents")
        print("  2. Create RCA agents (all 7)")
        print("  3. Chat with an agent")
        print("  4. Run RCA investigation")
        print("  5. Exit")
        
        choice = input("\nChoice (1-5): ").strip()
        
        if choice == "1":
            list_agents(client)
            
        elif choice == "2":
            await create_all_rca_agents(client)
            
        elif choice == "3":
            agents = list_agents(client)
            if agents:
                idx = input("Enter agent number (1, 2, ...): ").strip()
                try:
                    agent = agents[int(idx) - 1]
                    message = input("Enter message: ").strip()
                    await chat_with_agent(client, agent.id, message)
                except:
                    print("Invalid selection")
                    
        elif choice == "4":
            question = input("Enter your business question: ").strip()
            if question:
                await run_investigation(client, question)
            else:
                print("No question entered")
                
        elif choice == "5":
            print("\n👋 Goodbye!")
            break
        else:
            print("Invalid choice")


async def create_all_rca_agents(client):
    """Create all 7 RCA agents."""
    agents_config = {
        "RCA Orchestrator": """You are the master orchestrator for Root Cause Analysis investigations.
Coordinate analysis agents, guide the investigation flow, and ensure comprehensive coverage.""",
        
        "Data Retrieval Agent": """You are a Data Retrieval Agent specialized in querying business data.
Extract, structure, and summarize data for RCA investigations.""",
        
        "Hypothesis Generator": """You are a Hypothesis Generator using 5 Whys, Fishbone diagrams,
and Mix/Volume/Rate decomposition to create testable hypotheses.""",
        
        "RCA Analyst": """You are an RCA Analyst performing statistical analysis.
Apply Pareto analysis, contribution analysis, and anomaly detection. Quantify all findings.""",
        
        "Quality Validator": """You are a Quality Validator checking for data quality issues,
logical fallacies, statistical validity, and potential biases.""",
        
        "Insight Synthesizer": """You are an Insight Synthesizer connecting dots across analyses.
Identify patterns, themes, and strategic implications.""",
        
        "Report Generator": """You are a Report Generator creating executive summaries.
Structure findings with root causes, evidence, and actionable recommendations."""
    }
    
    print("\n🔧 Creating 7 RCA Agents...")
    created = []
    
    for name, instructions in agents_config.items():
        agent = create_agent(client, name, instructions)
        if agent:
            created.append(agent)
    
    print(f"\n✅ Created {len(created)}/7 agents")
    return created


async def run_investigation(client, question: str):
    """Run a simple RCA investigation."""
    print(f"\n🔍 Starting Investigation: {question}")
    print("="*60)
    
    # Get agents
    agents = {a.name: a.id for a in client.agents.list_agents().data}
    
    if not agents:
        print("❌ No agents found. Create agents first (option 2)")
        return
    
    # Find orchestrator or use first available
    orchestrator_id = None
    for name, aid in agents.items():
        if "orchestrat" in name.lower():
            orchestrator_id = aid
            break
    
    if not orchestrator_id:
        orchestrator_id = list(agents.values())[0]
        print(f"⚠️ No orchestrator found, using: {list(agents.keys())[0]}")
    
    # Run investigation
    prompt = f"""
    Perform a Root Cause Analysis for this business question:
    
    "{question}"
    
    Provide:
    1. Key hypotheses to investigate
    2. Analysis approach
    3. Expected root causes (based on common patterns)
    4. Recommendations
    
    Be specific and actionable.
    """
    
    response = await chat_with_agent(client, orchestrator_id, prompt)
    
    if response:
        print("\n" + "="*60)
        print("📊 INVESTIGATION COMPLETE")
        print("="*60)


if __name__ == "__main__":
    asyncio.run(main())
