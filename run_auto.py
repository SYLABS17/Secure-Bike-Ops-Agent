#!/usr/bin/env python3
"""
Auto-Discovery RCA Runner
=========================

Run an RCA investigation with auto-discovery.
Only requires: AZURE_AI_PROJECT_CONNECTION_STRING

Usage:
    python run_auto.py "Why did revenue drop?"
    python run_auto.py --discover              # Just show discovered config
    python run_auto.py --create-agents         # Discover and create missing agents
    python run_auto.py --create-agents --discover  # Create then show config
    python run_auto.py                         # Interactive mode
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


def prompt_for_connection_string():
    """Prompt user for connection string if not set."""
    print("\n" + "="*60)
    print("⚙️  AZURE AI FOUNDRY CONNECTION REQUIRED")
    print("="*60)
    print("\nGet from: AI Foundry Portal → Your Project → Settings → Properties")
    print("Format: https://<region>.api.azureml.ms;<sub-id>;<rg>;<project>\n")
    
    conn_str = input("Enter connection string: ").strip()
    
    if conn_str:
        os.environ["AZURE_AI_PROJECT_CONNECTION_STRING"] = conn_str
        
        # Offer to save
        save = input("\nSave to .env file? (y/n): ").strip().lower()
        if save == 'y':
            with open(".env", "w") as f:
                f.write(f"AZURE_AI_PROJECT_CONNECTION_STRING={conn_str}\n")
            print("✅ Saved to .env")
        
        return conn_str
    
    return None


async def main():
    """Main entry point."""
    
    print("\n🔍 Auto-Discovery Multi-Agent RCA System")
    print("="*50)
    
    # Parse flags
    create_agents = "--create-agents" in sys.argv or "-c" in sys.argv
    discover_only = "--discover" in sys.argv or "-d" in sys.argv
    
    # Filter out flags
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    
    # Check for connection string
    conn_str = os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING")
    
    if not conn_str:
        conn_str = prompt_for_connection_string()
        if not conn_str:
            print("\n❌ Connection string required. Exiting.")
            sys.exit(1)
    
    # Import after env is set
    from src.agent.auto_discovery_orchestrator import (
        AutoDiscoveryOrchestrator,
        ConfigDiscovery,
        discover_config,
        run_auto_investigation,
        Phase
    )
    
    # Handle --discover flag
    if discover_only:
        print("\n🔎 Discovering configuration...\n")
        
        discovery = ConfigDiscovery(conn_str)
        config = discovery.discover_all(create_missing=create_agents)
        
        print("="*60)
        print("📋 DISCOVERED CONFIGURATION")
        print("="*60)
        print(f"\n🔷 AI Foundry Project:")
        print(f"   Region: {config.region}")
        print(f"   Project: {config.project_name}")
        print(f"   Subscription: {config.subscription_id}")
        
        print(f"\n🤖 Agents ({len(config.agents)}):")
        expected = ["orchestrator", "data_retrieval", "hypothesis_generator", "rca_analyst", 
                   "validator", "insight_synthesizer", "report_generator"]
        for role in expected:
            if role in config.agents:
                print(f"   ✅ {role}: {config.agents[role][:25]}...")
            else:
                print(f"   ❌ {role}: MISSING")
        
        # Show extra agents
        extra = {k: v for k, v in config.agents.items() if k not in expected}
        if extra:
            print(f"\n   Other agents:")
            for name, aid in extra.items():
                print(f"   • {name}: {aid[:25]}...")
        
        print(f"\n📊 Databricks SQL:")
        if config.databricks_server_hostname:
            print(f"   Host: {config.databricks_server_hostname}")
            print(f"   HTTP Path: {config.databricks_http_path}")
        else:
            print("   ⚠️ Not configured")
            print("   Set DATABRICKS_SERVER_HOSTNAME and DATABRICKS_HTTP_PATH for data queries")
        
        print(f"\n🧠 Model: {config.model_deployment}")
        
        # Summary
        missing = discovery.get_missing_agents()
        if missing:
            print(f"\n⚠️  Missing {len(missing)} agents: {', '.join(missing)}")
            if not create_agents:
                print("   Use --create-agents flag to auto-create them")
        else:
            print(f"\n✅ All 7 RCA agents available!")
        
        if create_agents:
            print("\n🔧 Auto-created missing agents")
        
        print("="*60)
        return
    
    # Get question
    if args:
        question = " ".join(args)
    else:
        print("\n💬 Enter your business question")
        print("   (or press Enter for default)")
        question = input("   > ").strip()
        if not question:
            question = "What factors are affecting revenue performance?"
    
    print(f"\n📊 Question: {question}")
    if create_agents:
        print("🔧 Auto-create missing agents: ENABLED")
    print("-"*50)
    
    # Run investigation with auto-discovery
    result = await run_auto_investigation(
        question, 
        conn_str, 
        verbose=True,
        auto_create_agents=create_agents
    )
    
    # Print final report
    print("\n" + "="*60)
    print("📊 FINAL REPORT")
    print("="*60)
    
    if result.get("status") == "completed":
        print(result.get("report", "No report generated"))
        
        print("\n" + "-"*40)
        print(f"✅ Investigation completed")
        print(f"   Time: {result.get('total_time_ms', 0)/1000:.1f}s")
        print(f"   Data queries: {result.get('data_queries', 0)}")
        print(f"   Agents used: {', '.join(result.get('agents_used', []))}")
    else:
        print(f"❌ Investigation failed: {result.get('error', 'Unknown error')}")
        if result.get("phase_failed"):
            print(f"   Failed at: {result['phase_failed']}")


if __name__ == "__main__":
    asyncio.run(main())
