#!/usr/bin/env python3
"""
Test Azure AI Foundry with correct token audience.
"""

import os
import requests
from dotenv import load_dotenv

load_dotenv()

def get_token_with_audience(audience: str):
    """Get token for specific audience."""
    from azure.identity import AzureCliCredential
    credential = AzureCliCredential()
    token = credential.get_token(f"{audience}/.default")
    return token.token

def test_with_different_audiences():
    """Test API with different token audiences."""
    endpoint = os.getenv("AZURE_AI_ENDPOINT", "").rstrip('/')
    
    audiences = [
        "https://cognitiveservices.azure.com",
        "https://management.azure.com",
        "https://ml.azure.com",
    ]
    
    # API paths to try
    api_paths = [
        "/assistants?api-version=2024-07-01-preview",
        "/agents?api-version=2024-07-01-preview",
        "/openai/assistants?api-version=2024-07-01-preview",
        "/openai/agents?api-version=2024-07-01-preview",
    ]
    
    for audience in audiences:
        print(f"\n{'='*60}")
        print(f"Testing audience: {audience}")
        print('='*60)
        
        try:
            token = get_token_with_audience(audience)
            print(f"✅ Got token for {audience}")
            
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json"
            }
            
            for path in api_paths:
                url = f"{endpoint}{path}"
                try:
                    response = requests.get(url, headers=headers, timeout=15)
                    status = response.status_code
                    
                    if status == 200:
                        data = response.json()
                        agents = data.get("data", data.get("value", []))
                        print(f"  ✅ {path[:40]}: {len(agents)} agents found!")
                        for a in agents[:3]:
                            print(f"      - {a.get('name', a.get('id', '?'))}")
                        return audience, path  # Found working combination!
                    else:
                        print(f"  ❌ {path[:40]}: {status}")
                except Exception as e:
                    print(f"  ❌ {path[:40]}: {str(e)[:40]}")
                    
        except Exception as e:
            print(f"❌ Could not get token: {e}")
    
    return None, None


def test_base_endpoint():
    """Try the base endpoint without /api/projects/rca."""
    print(f"\n{'='*60}")
    print("Testing with BASE endpoint (without /api/projects)")
    print('='*60)
    
    # Try base endpoint from the configured Azure AI endpoint.
    endpoint = os.getenv("AZURE_AI_ENDPOINT", "").rstrip("/")
    if not endpoint:
        print("AZURE_AI_ENDPOINT is not set; skipping base endpoint test.")
        return
    base = endpoint.split("/api/projects/")[0]
    
    from azure.identity import AzureCliCredential
    credential = AzureCliCredential()
    token = credential.get_token("https://cognitiveservices.azure.com/.default").token
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    paths = [
        "/openai/assistants?api-version=2024-07-01-preview",
        "/openai/deployments?api-version=2024-07-01-preview",
        "/assistants?api-version=2024-07-01-preview",
    ]
    
    for path in paths:
        url = f"{base}{path}"
        try:
            response = requests.get(url, headers=headers, timeout=15)
            print(f"{path[:50]}: {response.status_code}")
            if response.status_code == 200:
                data = response.json()
                print(f"  ✅ Success! Data: {str(data)[:100]}")
        except Exception as e:
            print(f"{path[:50]}: Error - {e}")


if __name__ == "__main__":
    print("🔍 Testing Azure AI Foundry API with different audiences\n")
    
    # Test with project endpoint
    working_audience, working_path = test_with_different_audiences()
    
    if working_audience:
        print(f"\n✅ FOUND WORKING COMBINATION:")
        print(f"   Audience: {working_audience}")
        print(f"   Path: {working_path}")
    else:
        # Try base endpoint
        test_base_endpoint()
        
        print("\n" + "="*60)
        print("No working combination found with bearer tokens.")
        print("="*60)
        print("""
NEXT STEP: Use API Key Authentication

1. Go to Azure Portal:
    https://portal.azure.com/#view/Microsoft_Azure_ProjectOxford/CognitiveServicesHub/~/CognitiveServices/resourceId/%2Fsubscriptions%2F<subscription-id>%2FresourceGroups%2F<resource-group>%2Fproviders%2FMicrosoft.CognitiveServices%2Faccounts%2F<resource-name>

2. Or navigate manually:
    - Search for your Azure AI resource
   - Click "Keys and Endpoint" in left sidebar
   - Copy "KEY 1"

3. Paste the key here (or add to .env as AZURE_AI_API_KEY):
""")
