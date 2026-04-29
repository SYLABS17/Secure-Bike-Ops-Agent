#!/usr/bin/env python3
"""
Diagnose Azure AI Foundry Authentication Issues
================================================
This script tests different authentication methods to find what works.
"""

import os
import sys
from dotenv import load_dotenv

load_dotenv()

def print_header(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print('='*60)

def test_1_check_env():
    """Check environment variables."""
    print_header("TEST 1: Environment Variables")
    
    endpoint = os.getenv("AZURE_AI_ENDPOINT", "")
    conn_str = os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING", "")
    
    print(f"AZURE_AI_ENDPOINT: {endpoint[:60]}..." if len(endpoint) > 60 else f"AZURE_AI_ENDPOINT: {endpoint}")
    print(f"AZURE_AI_PROJECT_CONNECTION_STRING: {conn_str[:60]}..." if len(conn_str) > 60 else f"AZURE_AI_PROJECT_CONNECTION_STRING: {conn_str}")
    
    return endpoint, conn_str

def test_2_default_credential():
    """Test DefaultAzureCredential token acquisition."""
    print_header("TEST 2: DefaultAzureCredential")
    
    try:
        from azure.identity import DefaultAzureCredential
        credential = DefaultAzureCredential()
        
        # Try different scopes
        scopes_to_try = [
            ("https://cognitiveservices.azure.com/.default", "Cognitive Services"),
            ("https://management.azure.com/.default", "Azure Management"),
        ]
        
        for scope, name in scopes_to_try:
            try:
                token = credential.get_token(scope)
                print(f"✅ {name}: Got token (expires: {token.expires_on})")
            except Exception as e:
                print(f"❌ {name}: {str(e)[:80]}")
        
        return credential
    except Exception as e:
        print(f"❌ Failed to create credential: {e}")
        return None

def test_3_cli_credential():
    """Test AzureCliCredential specifically."""
    print_header("TEST 3: AzureCliCredential")
    
    try:
        from azure.identity import AzureCliCredential
        credential = AzureCliCredential()
        
        token = credential.get_token("https://cognitiveservices.azure.com/.default")
        print(f"✅ Got token via Azure CLI (expires: {token.expires_on})")
        return credential
    except Exception as e:
        print(f"❌ AzureCliCredential failed: {e}")
        return None

def test_4_list_agents_with_requests(endpoint, credential):
    """Try listing agents using raw REST API."""
    print_header("TEST 4: Direct REST API Call")
    
    if not credential:
        print("⏭️  Skipped (no credential)")
        return
    
    try:
        import requests
        
        # Get token for cognitive services
        token = credential.get_token("https://cognitiveservices.azure.com/.default")
        
        # Build the agents list URL
        # Format: {endpoint}/assistants?api-version=2024-07-01-preview
        base_endpoint = endpoint.rstrip('/')
        
        # Try different API paths
        api_paths = [
            f"{base_endpoint}/assistants?api-version=2024-07-01-preview",
            f"{base_endpoint}/agents?api-version=2024-07-01-preview",
            f"{base_endpoint}/openai/assistants?api-version=2024-07-01-preview",
        ]
        
        headers = {
            "Authorization": f"Bearer {token.token}",
            "Content-Type": "application/json"
        }
        
        for url in api_paths:
            try:
                print(f"\nTrying: {url[:70]}...")
                response = requests.get(url, headers=headers, timeout=30)
                print(f"  Status: {response.status_code}")
                if response.status_code == 200:
                    data = response.json()
                    agents = data.get("data", data.get("value", []))
                    print(f"  ✅ Found {len(agents)} agents!")
                    for agent in agents[:5]:
                        name = agent.get("name", agent.get("id", "unknown"))
                        print(f"     - {name}")
                    return True
                else:
                    print(f"  Response: {response.text[:100]}")
            except Exception as e:
                print(f"  Error: {str(e)[:60]}")
        
        return False
    except Exception as e:
        print(f"❌ REST API test failed: {e}")
        return False

def test_5_sdk_with_cli_credential(endpoint):
    """Try SDK with explicit AzureCliCredential."""
    print_header("TEST 5: SDK with AzureCliCredential")
    
    try:
        from azure.ai.projects import AIProjectClient
        from azure.identity import AzureCliCredential
        
        credential = AzureCliCredential()
        
        # Get required params from env
        sub_id = os.getenv("AZURE_AI_SUBSCRIPTION_ID", "")
        rg = os.getenv("AZURE_AI_RESOURCE_GROUP", "")
        project = os.getenv("AZURE_AI_PROJECT_NAME", "")
        
        print(f"Endpoint: {endpoint}")
        print(f"Subscription: {sub_id}")
        print(f"Resource Group: {rg}")
        print(f"Project: {project}")
        
        # Try creating client
        try:
            client = AIProjectClient(
                endpoint=endpoint,
                subscription_id=sub_id,
                resource_group_name=rg,
                project_name=project,
                credential=credential
            )
            print("✅ Client created successfully")
            
            # Try listing agents
            print("Attempting to list agents...")
            agents = client.agents.list_agents()
            print(f"✅ list_agents() succeeded!")
            
            count = 0
            for agent in agents.data:
                count += 1
                print(f"   - {agent.name} ({agent.id[:20]}...)")
            print(f"Total: {count} agents")
            return True
            
        except TypeError as e:
            # SDK signature mismatch - try simpler form
            print(f"SDK requires different params, trying endpoint-only...")
            try:
                client = AIProjectClient(
                    endpoint=endpoint,
                    credential=credential
                )
                agents = client.agents.list_agents()
                print(f"✅ list_agents() succeeded with endpoint-only!")
                return True
            except Exception as e2:
                print(f"❌ Endpoint-only also failed: {e2}")
                return False
                
    except Exception as e:
        print(f"❌ SDK test failed: {e}")
        return False

def test_6_check_api_key():
    """Check if API key authentication is available."""
    print_header("TEST 6: API Key Check")
    
    # Look for API key in common env vars
    key_vars = [
        "AZURE_AI_API_KEY",
        "AZURE_OPENAI_API_KEY", 
        "COGNITIVE_SERVICES_API_KEY",
        "AZURE_API_KEY"
    ]
    
    for var in key_vars:
        val = os.getenv(var, "")
        if val:
            print(f"✅ Found {var}: {val[:8]}...")
            return val
    
    print("No API key found in environment.")
    print("\n💡 TIP: You can get an API key from Azure Portal:")
    print("   <your-azure-ai-resource> → Keys and Endpoint → Key 1")
    print("   Then add to .env: AZURE_AI_API_KEY=your-key-here")
    return None

def test_7_try_api_key_auth(endpoint):
    """Try authentication with API key."""
    print_header("TEST 7: API Key Authentication")
    
    api_key = os.getenv("AZURE_AI_API_KEY", "")
    if not api_key:
        print("⏭️  Skipped (no API key set)")
        return False
    
    try:
        import requests
        
        base_endpoint = endpoint.rstrip('/')
        url = f"{base_endpoint}/openai/assistants?api-version=2024-07-01-preview"
        
        headers = {
            "api-key": api_key,
            "Content-Type": "application/json"
        }
        
        print(f"Trying: {url[:70]}...")
        response = requests.get(url, headers=headers, timeout=30)
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            agents = data.get("data", [])
            print(f"✅ Found {len(agents)} agents with API key!")
            return True
        else:
            print(f"Response: {response.text[:150]}")
            return False
            
    except Exception as e:
        print(f"❌ API key auth failed: {e}")
        return False


def main():
    print("\n" + "🔍 " + "="*56)
    print("   AZURE AI FOUNDRY AUTHENTICATION DIAGNOSTICS")
    print("="*60)
    
    # Run tests
    endpoint, conn_str = test_1_check_env()
    credential = test_2_default_credential()
    cli_credential = test_3_cli_credential()
    
    # Use the best credential we found
    best_credential = cli_credential or credential
    
    if endpoint:
        test_4_list_agents_with_requests(endpoint, best_credential)
        test_5_sdk_with_cli_credential(endpoint)
    
    test_6_check_api_key()
    if endpoint:
        test_7_try_api_key_auth(endpoint)
    
    # Summary
    print_header("SUMMARY & RECOMMENDATIONS")
    print("""
If all tests failed with 'Unauthorized':

1. WAIT 5-10 MORE MINUTES for role propagation
   Role assignments can take time to fully propagate.

2. TRY API KEY AUTHENTICATION:
    a. Go to Azure Portal → <your-azure-ai-resource> → Keys and Endpoint
   b. Copy "Key 1"
   c. Add to your .env file:
      AZURE_AI_API_KEY=your-key-here
   d. Re-run this script

3. CHECK AZURE AI FOUNDRY PORTAL DIRECTLY:
   a. Go to https://ai.azure.com
   b. Open project 'rca'
   c. Click on Agents
   d. Verify your agents are visible there

4. If agents show in portal but not here:
   The issue is authentication. API key should work.
""")


if __name__ == "__main__":
    main()
