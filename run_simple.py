#!/usr/bin/env python3
"""
Quick Start Script - Run RCA with Databricks SQL
====================================================

This script helps you get started quickly. Just provide your credentials
and it will run an investigation using your Databricks SQL.

Usage:
    python run_simple.py "Why did revenue drop?"
    python run_simple.py  # Uses default question
"""

import asyncio
import os
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv


def check_and_prompt_config():
    """Check configuration and prompt for missing values."""
    
    # Try loading existing config
    if Path(".env").exists():
        load_dotenv(".env")
    elif Path(".env.simple").exists():
        load_dotenv(".env.simple")
    
    required = {
        "AZURE_AI_PROJECT_CONNECTION_STRING": "Azure AI Foundry connection string",
        "DATABRICKS_SERVER_HOSTNAME": "Databricks Server hostname",
        "DATABRICKS_HTTP_PATH": "Databricks SQL warehouse HTTP path",
        "DATABRICKS_TOKEN": "Databricks access token"
    }
    
    missing = []
    for key, desc in required.items():
        if not os.getenv(key):
            missing.append((key, desc))
    
    if missing:
        print("\n" + "="*60)
        print("⚙️  CONFIGURATION REQUIRED")
        print("="*60)
        print("\nThe following settings are missing:\n")
        
        env_content = []
        for key, desc in missing:
            print(f"  • {desc}")
            value = input(f"    Enter {key}: ").strip()
            if value:
                os.environ[key] = value
                env_content.append(f"{key}={value}")
        
        # Offer to save to .env
        if env_content:
            save = input("\nSave these to .env file? (y/n): ").strip().lower()
            if save == 'y':
                with open(".env", "a") as f:
                    f.write("\n# Added by run_simple.py\n")
                    for line in env_content:
                        f.write(line + "\n")
                print("✅ Saved to .env")
        
        print()
    
    # Verify all required are now set
    for key, _ in required.items():
        if not os.getenv(key):
            print(f"❌ Missing required: {key}")
            return False
    
    return True


async def main():
    """Main entry point."""
    
    print("\n🔍 RCA Agent - Quick Start")
    print("="*40)
    
    # Check config
    if not check_and_prompt_config():
        print("\n❌ Configuration incomplete. Please set all required values.")
        print("   Copy .env.simple to .env and fill in your values.")
        sys.exit(1)
    
    # Get question
    if len(sys.argv) > 1:
        question = " ".join(sys.argv[1:])
    else:
        print("\n💬 Enter your business question")
        print("   (or press Enter for default)")
        question = input("   > ").strip()
        if not question:
            question = "What are the key factors affecting revenue performance?"
    
    print(f"\n📊 Investigating: {question}\n")
    print("-"*40)
    
    # Run investigation
    from src.agent.databricks_agent_orchestrator import run_simple_investigation
    
    result = await run_simple_investigation(question, verbose=True)
    
    # Print report
    print("\n" + "="*60)
    print("📊 INVESTIGATION REPORT")
    print("="*60)
    
    if result.get("status") == "completed":
        print(result.get("report", "No report generated"))
        
        print("\n" + "-"*40)
        print(f"✅ Completed in {result.get('total_time_ms', 0)/1000:.1f}s")
        print(f"   Data queries: {result.get('data_queries', 0)}")
    else:
        print(f"❌ Investigation failed: {result.get('error', 'Unknown error')}")


if __name__ == "__main__":
    asyncio.run(main())
