"""
Azure AI Foundry Client
=======================

Clean, simple client for interacting with Azure AI Foundry agents
using the REST API (OpenAI Assistants compatible).
"""

import logging
import asyncio
from typing import Dict, Any, List, Optional
import requests

from src.config.settings import settings

logger = logging.getLogger(__name__)


class AzureAIClient:
    """
    Client for Azure AI Foundry using REST API.
    
    This client uses the OpenAI Assistants API format which is compatible
    with Azure AI Foundry when using API key authentication.
    """
    
    API_VERSION = "2024-07-01-preview"
    
    def __init__(self, endpoint: str = None, api_key: str = None):
        """
        Initialize the Azure AI client.
        
        Args:
            endpoint: Azure AI endpoint URL (defaults to settings)
            api_key: API key (defaults to settings)
        """
        self.endpoint = endpoint or settings.azure_ai.endpoint
        self.api_key = api_key or settings.azure_ai.api_key
        self.base_url = self._get_base_url()
        
    def _get_base_url(self) -> str:
        """Extract base URL from endpoint."""
        if "/api/projects/" in self.endpoint:
            return self.endpoint.split("/api/projects/")[0]
        return self.endpoint.rstrip("/")
    
    def _get_headers(self) -> Dict[str, str]:
        """Get headers for API requests."""
        return {
            "api-key": self.api_key,
            "Content-Type": "application/json"
        }
    
    # =========================================================================
    # Agent Management
    # =========================================================================
    
    def list_agents(self) -> List[Dict[str, Any]]:
        """List all agents (assistants) in the project."""
        url = f"{self.base_url}/openai/assistants?api-version={self.API_VERSION}"
        
        response = requests.get(url, headers=self._get_headers(), timeout=30)
        response.raise_for_status()
        
        return response.json().get("data", [])
    
    def create_agent(
        self,
        name: str,
        instructions: str,
        model: str = None
    ) -> Dict[str, Any]:
        """
        Create a new agent.
        
        Args:
            name: Agent name
            instructions: System instructions for the agent
            model: Model deployment name (defaults to settings)
            
        Returns:
            Created agent data including ID
        """
        url = f"{self.base_url}/openai/assistants?api-version={self.API_VERSION}"
        
        payload = {
            "model": model or settings.azure_ai.model_deployment,
            "name": name,
            "instructions": instructions
        }
        
        response = requests.post(url, headers=self._get_headers(), json=payload, timeout=30)
        response.raise_for_status()
        
        return response.json()
    
    def get_agent(self, agent_id: str) -> Dict[str, Any]:
        """Get agent details by ID."""
        url = f"{self.base_url}/openai/assistants/{agent_id}?api-version={self.API_VERSION}"
        
        response = requests.get(url, headers=self._get_headers(), timeout=30)
        response.raise_for_status()
        
        return response.json()
    
    def delete_agent(self, agent_id: str) -> bool:
        """Delete an agent by ID."""
        url = f"{self.base_url}/openai/assistants/{agent_id}?api-version={self.API_VERSION}"
        
        response = requests.delete(url, headers=self._get_headers(), timeout=30)
        return response.status_code in [200, 204]
    
    # =========================================================================
    # Conversation (Threads)
    # =========================================================================
    
    async def run_agent(
        self,
        agent_id: str,
        message: str,
        timeout: int = 180
    ) -> str:
        """
        Run an agent with a message and get the response.
        
        This is a high-level method that:
        1. Creates a thread
        2. Adds the message
        3. Runs the agent
        4. Waits for completion
        5. Returns the response
        
        Args:
            agent_id: The agent/assistant ID
            message: User message to send
            timeout: Maximum seconds to wait
            
        Returns:
            Agent's response text
        """
        headers = self._get_headers()
        
        # Step 1: Create thread
        thread_url = f"{self.base_url}/openai/threads?api-version={self.API_VERSION}"
        thread_resp = requests.post(thread_url, headers=headers, json={}, timeout=30)
        thread_resp.raise_for_status()
        thread_id = thread_resp.json().get("id")
        
        try:
            # Step 2: Add message
            msg_url = f"{self.base_url}/openai/threads/{thread_id}/messages?api-version={self.API_VERSION}"
            msg_payload = {"role": "user", "content": message}
            requests.post(msg_url, headers=headers, json=msg_payload, timeout=30).raise_for_status()
            
            # Step 3: Create run
            run_url = f"{self.base_url}/openai/threads/{thread_id}/runs?api-version={self.API_VERSION}"
            run_payload = {"assistant_id": agent_id}
            run_resp = requests.post(run_url, headers=headers, json=run_payload, timeout=30)
            run_resp.raise_for_status()
            run_id = run_resp.json().get("id")
            
            # Step 4: Poll for completion
            status_url = f"{self.base_url}/openai/threads/{thread_id}/runs/{run_id}?api-version={self.API_VERSION}"
            
            for _ in range(timeout):
                await asyncio.sleep(1)
                status_resp = requests.get(status_url, headers=headers, timeout=30)
                status_data = status_resp.json()
                status = status_data.get("status")
                
                if status == "completed":
                    break
                elif status in ["failed", "cancelled", "expired"]:
                    error = status_data.get("last_error", {}).get("message", status)
                    raise RuntimeError(f"Agent run failed: {error}")
            else:
                raise TimeoutError("Agent run timed out")
            
            # Step 5: Get response
            list_url = f"{self.base_url}/openai/threads/{thread_id}/messages?api-version={self.API_VERSION}"
            list_resp = requests.get(list_url, headers=headers, timeout=30)
            list_resp.raise_for_status()
            messages = list_resp.json().get("data", [])
            
            for msg in messages:
                if msg.get("role") == "assistant":
                    content = msg.get("content", [])
                    if content and content[0].get("type") == "text":
                        return content[0].get("text", {}).get("value", "")
            
            return "No response from agent"
            
        finally:
            # Cleanup: delete thread
            try:
                del_url = f"{self.base_url}/openai/threads/{thread_id}?api-version={self.API_VERSION}"
                requests.delete(del_url, headers=headers, timeout=10)
            except:
                pass
    
    # =========================================================================
    # Direct Chat Completion (without agents)
    # =========================================================================
    
    def chat_completion(
        self,
        messages: List[Dict[str, str]],
        model: str = None,
        max_tokens: int = 4096
    ) -> str:
        """
        Direct chat completion without using agents.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            model: Model deployment name
            max_tokens: Maximum tokens in response
            
        Returns:
            Assistant's response text
        """
        model = model or settings.azure_ai.model_deployment
        url = f"{self.base_url}/openai/deployments/{model}/chat/completions?api-version={self.API_VERSION}"
        
        payload = {
            "messages": messages,
            "max_tokens": max_tokens
        }
        
        response = requests.post(url, headers=self._get_headers(), json=payload, timeout=120)
        response.raise_for_status()
        
        result = response.json()
        return result.get("choices", [{}])[0].get("message", {}).get("content", "")
