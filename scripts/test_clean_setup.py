"""
Quick test script for the new clean architecture.
Run: python scripts/test_clean_setup.py
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def main():
    print("\n" + "=" * 60)
    print("Clean Architecture Test")
    print("=" * 60 + "\n")
    
    # Test imports
    print("1. Testing imports...")
    
    try:
        from src.config import settings
        print("   ✅ src.config.settings")
    except ImportError as e:
        print(f"   ❌ src.config.settings: {e}")
        return False
    
    try:
        from src.clients import AzureAIClient
        print("   ✅ src.clients.AzureAIClient")
    except ImportError as e:
        print(f"   ❌ src.clients: {e}")
        return False
    
    try:
        from src.agents import AgentRegistry, RCAOrchestrator, Phase
        print("   ✅ src.agents (Registry, Orchestrator, Phase)")
    except ImportError as e:
        print(f"   ❌ src.agents: {e}")
        return False
    
    # Test configuration
    print("\n2. Configuration...")
    print(f"   Endpoint:    {settings.azure_ai.endpoint[:50] + '...' if settings.azure_ai.endpoint else 'NOT SET'}")
    print(f"   API Key:     {'*' * 10 if settings.azure_ai.api_key else 'NOT SET'}")
    print(f"   Model:       {settings.azure_ai.model_deployment or 'NOT SET'}")
    print(f"   Configured:  {'✅' if settings.azure_ai.is_configured else '❌'}")
    
    if not settings.azure_ai.is_configured:
        print("\n   ⚠️  Please configure .env file")
        return False
    
    # Test client
    print("\n3. Testing Azure AI client...")
    try:
        client = AzureAIClient()
        agents = client.list_agents()
        print(f"   ✅ Connected! Found {len(agents)} agents")
        
        for agent in agents[:5]:
            print(f"      - {agent.get('name', 'Unknown')}")
    except Exception as e:
        print(f"   ❌ Connection failed: {e}")
        return False
    
    # Test registry
    print("\n4. Testing agent registry...")
    try:
        registry = AgentRegistry(client=client)
        registry.discover()
        print(f"   ✅ Discovered {len(registry.agents)} agents:")
        
        for role, agent_id in registry.agents.items():
            print(f"      - {role}")
            
        missing = registry.get_missing_roles()
        if missing:
            print(f"   ⚠️  Missing: {', '.join(missing)}")
    except Exception as e:
        print(f"   ❌ Registry failed: {e}")
        return False
    
    print("\n" + "=" * 60)
    print("✅ All tests passed!")
    print("\nTo run the app:")
    print("   streamlit run app_clean.py")
    print("=" * 60 + "\n")
    
    return True


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
