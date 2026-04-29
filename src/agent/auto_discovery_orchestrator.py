"""
Auto-Discovery Orchestrator
===========================

This orchestrator automatically discovers:
1. All agents in your Azure AI Foundry project
2. Fabric Data Agent connection from project resources

You only need to provide: AZURE_AI_PROJECT_CONNECTION_STRING

Everything else is discovered automatically!
"""

import os
import json
import asyncio
import logging
import re
from datetime import datetime
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum
import time
import uuid

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import MessageRole, RunStatus
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv
import requests
import yaml

load_dotenv()
logger = logging.getLogger(__name__)

# Path to agent prompts configuration
PROMPTS_FILE = os.path.join(os.path.dirname(__file__), "..", "..", "config", "multi_agent_prompts.yaml")


class Phase(Enum):
    """Investigation phases matching your architecture."""
    INITIALIZATION = "initialization"
    DATA_RETRIEVAL = "data_retrieval"
    HYPOTHESIS_GENERATION = "hypothesis_generation"
    ANALYSIS = "analysis"
    VALIDATION = "validation"
    SYNTHESIS = "synthesis"
    REPORTING = "reporting"
    COMPLETE = "complete"


@dataclass
class DiscoveredConfig:
    """Auto-discovered configuration."""
    # AI Foundry
    project_connection_string: str = ""
    subscription_id: str = ""
    resource_group: str = ""
    project_name: str = ""
    region: str = ""
    
    # Discovered Agents (role -> agent_id)
    agents: Dict[str, str] = field(default_factory=dict)
    
    # Fabric Data Agent
    fabric_workspace_id: str = ""
    fabric_data_agent_id: str = ""
    fabric_tenant_id: str = ""
    
    # Model
    model_deployment: str = "gpt-4o"


@dataclass 
class InvestigationState:
    """State of an investigation."""
    investigation_id: str
    question: str
    current_phase: Phase = Phase.INITIALIZATION
    
    # Data accumulated through phases
    raw_data: Dict[str, Any] = field(default_factory=dict)
    hypotheses: List[Dict] = field(default_factory=list)
    analysis_results: List[Dict] = field(default_factory=list)
    validation_results: Dict[str, Any] = field(default_factory=dict)
    insights: str = ""
    final_report: str = ""
    
    # Metadata
    started_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    phase_timings: Dict[str, int] = field(default_factory=dict)
    data_queries: int = 0
    errors: List[str] = field(default_factory=list)


class ConfigDiscovery:
    """
    Auto-discovers all configuration from Azure AI Foundry project.
    
    Only requires: AZURE_AI_ENDPOINT + AZURE_AI_PROJECT_NAME (or connection string)
    Discovers: Agents, Fabric connection, Model deployments
    """
    
    # Agent name patterns to role mapping
    AGENT_ROLE_PATTERNS = {
        "orchestrator": ["orchestrat", "coordinator", "main"],
        "data_retrieval": ["data", "retriev", "fetch", "query"],
        "hypothesis_generator": ["hypothesis", "hypothes", "idea", "generator"],
        "rca_analyst": ["analyst", "rca", "analysis", "statistic"],
        "validator": ["validat", "quality", "check", "verify"],
        "insight_synthesizer": ["insight", "synthesi", "connect"],
        "report_generator": ["report", "summary", "output", "present"]
    }

    # Explicit mapping for your known agent names → roles.
    # This avoids any ambiguity with pattern matching and ensures that
    # agents created via azd like "RCAOrchestratorAgent" are always
    # mapped correctly.
    EXPLICIT_AGENT_NAME_TO_ROLE = {
        # Orchestrator
        "rcaorchestratoragent": "orchestrator",
        # Data retrieval specialist (note: "Retrival" spelling from your env)
        "dataretrivalspecialist": "data_retrieval",
        # Hypothesis
        "hypothesisagent": "hypothesis_generator",
        # RCA analyst
        "rcaanalystagent": "rca_analyst",
        # Validator
        "validationagent": "validator",
        # Insight synthesizer
        "insightsynthesizer": "insight_synthesizer",
        # Executive report generator (if present)
        "executivereportgenerator": "report_generator",
    }
    
    def __init__(self, connection_string: str = None):
        """Initialize with connection string, endpoint, or separate parameters."""
        # Check for API key first (preferred for new projects)
        self.api_key = os.getenv("AZURE_AI_API_KEY", "")
        
        # Use API key credential if available, otherwise DefaultAzureCredential
        if self.api_key:
            from azure.core.credentials import AzureKeyCredential
            self.credential = AzureKeyCredential(self.api_key)
            logger.info("Using API key authentication")
        else:
            self.credential = DefaultAzureCredential()
            logger.info("Using DefaultAzureCredential authentication")
        
        self.config = DiscoveredConfig()
        
        # Try separate env vars first (recommended method)
        self.endpoint = os.getenv("AZURE_AI_ENDPOINT", "")
        self.subscription_id = os.getenv("AZURE_AI_SUBSCRIPTION_ID", "")
        self.resource_group = os.getenv("AZURE_AI_RESOURCE_GROUP", "")
        self.project_name = os.getenv("AZURE_AI_PROJECT_NAME", "")
        
        # Fall back to connection string
        self.connection_string = connection_string or os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING", "")
        
        if self.endpoint and self.project_name:
            # Use separate parameters
            self.config.region = self._extract_region(self.endpoint)
            self.config.subscription_id = self.subscription_id
            self.config.resource_group = self.resource_group
            self.config.project_name = self.project_name
            self.config.project_connection_string = f"{self.endpoint};{self.subscription_id};{self.resource_group};{self.project_name}"
            logger.info(f"Using separate params: endpoint={self.endpoint}, project={self.project_name}")
        elif self.connection_string:
            self._parse_connection_string()
    
    def _extract_region(self, endpoint: str) -> str:
        """Extract region/resource name from endpoint."""
        match = re.search(r'https://([^.]+)\.', endpoint)
        return match.group(1) if match else "unknown"
    
    def _parse_connection_string(self):
        """Parse the AI Foundry connection string or endpoint."""
        conn = self.connection_string.strip()
        
        # Format 1: Direct endpoint URL
        # https://<resource>.services.ai.azure.com/api/projects/<project>
        if conn.startswith("https://") and "/api/projects/" in conn:
            self.config.project_connection_string = conn
            
            # Extract resource name and project from URL
            # Pattern: https://<resource>.services.ai.azure.com/api/projects/<project>
            match = re.match(r'https://([^.]+)\.services\.ai\.azure\.com/api/projects/([^/]+)', conn)
            if match:
                resource_name = match.group(1)
                project_name = match.group(2)
                self.config.project_name = project_name
                self.config.region = "azure-ai-services"  # Will be resolved later
                logger.info(f"Parsed endpoint: resource={resource_name}, project={project_name}")
            return
        
        # Format 2: Connection string with semicolons
        # <endpoint>;<subscription_id>;<resource_group>;<project_name>
        parts = conn.split(";")
        if len(parts) >= 4:
            self.config.project_connection_string = conn
            
            # Extract region from endpoint
            endpoint = parts[0]
            region_match = re.search(r'https://([^.]+)\.', endpoint)
            if region_match:
                self.config.region = region_match.group(1)
            
            self.config.subscription_id = parts[1]
            self.config.resource_group = parts[2]
            self.config.project_name = parts[3]
            
            logger.info(f"Parsed connection: project={self.config.project_name}, region={self.config.region}")
            return
        
        # Format 3: Just an endpoint URL (legacy)
        if conn.startswith("https://"):
            self.config.project_connection_string = conn
            region_match = re.search(r'https://([^.]+)\.', conn)
            if region_match:
                self.config.region = region_match.group(1)
            logger.info(f"Using endpoint directly: {conn[:50]}...")
    
    def _match_agent_role(self, agent_name: str) -> Optional[str]:
        """Match an agent name to a role based on patterns."""
        name_lower = agent_name.lower().replace("-", "").replace("_", "")

        # 1) Try exact name mapping first (for your pre-created agents)
        if name_lower in self.EXPLICIT_AGENT_NAME_TO_ROLE:
            return self.EXPLICIT_AGENT_NAME_TO_ROLE[name_lower]

        # 2) Fallback to pattern-based matching
        for role, patterns in self.AGENT_ROLE_PATTERNS.items():
            for pattern in patterns:
                if pattern in name_lower:
                    return role

        return None
    
    def _load_agent_prompts(self) -> Dict[str, Dict[str, Any]]:
        """Load agent prompts from multi_agent_prompts.yaml."""
        try:
            if os.path.exists(PROMPTS_FILE):
                with open(PROMPTS_FILE, 'r', encoding='utf-8') as f:
                    return yaml.safe_load(f) or {}
        except Exception as e:
            logger.warning(f"Could not load prompts file: {e}")
        return {}
    
    def _get_default_prompt(self, role: str) -> str:
        """Get a default prompt for an agent role if prompts file not available."""
        default_prompts = {
            "orchestrator": """You are the master orchestrator for Root Cause Analysis investigations. 
Coordinate analysis agents, guide the investigation flow, and ensure comprehensive coverage of all hypotheses.""",
            
            "data_retrieval": """You are a Data Retrieval Agent specialized in querying business data.
Extract, structure, and summarize data for RCA investigations. Focus on key metrics, dimensions, and trends.""",
            
            "hypothesis_generator": """You are a Hypothesis Generator for RCA investigations.
Use frameworks like 5 Whys, Fishbone diagrams, and Mix/Volume/Rate decomposition to generate testable hypotheses.""",
            
            "rca_analyst": """You are an RCA Analyst performing statistical analysis.
Apply Pareto analysis, contribution analysis, anomaly detection, and trend analysis. Quantify all findings.""",
            
            "validator": """You are a Quality Validator for RCA findings.
Check for data quality issues, logical fallacies, statistical validity, and potential biases.""",
            
            "insight_synthesizer": """You are an Insight Synthesizer connecting dots across analyses.
Identify patterns, themes, and strategic implications. Surface 'aha moments' from the investigation.""",
            
            "report_generator": """You are a Report Generator creating executive RCA summaries.
Structure findings with executive summary, ranked root causes, evidence, and actionable recommendations."""
        }
        return default_prompts.get(role, f"You are an AI assistant for {role} tasks.")
    
    def create_missing_agents(
        self,
        required_roles: List[str] = None,
        model: str = None
    ) -> Dict[str, str]:
        """
        Create agents that don't exist in the AI Foundry project.
        
        Args:
            required_roles: List of roles to ensure exist. If None, creates all 7 agents.
            model: Model deployment name to use. Defaults to gpt-4o.
            
        Returns:
            Dict mapping role -> agent_id (including newly created ones)
        """
        if not required_roles:
            required_roles = list(self.AGENT_ROLE_PATTERNS.keys())
        
        model = model or self.config.model_deployment or "gpt-4o"
        
        # Load prompts from yaml
        prompts_config = self._load_agent_prompts()
        
        # Determine which agents need to be created
        missing_roles = [role for role in required_roles if role not in self.config.agents]
        
        if not missing_roles:
            logger.info("All required agents already exist")
            return self.config.agents
        
        logger.info(f"Creating {len(missing_roles)} missing agents: {missing_roles}")
        
        try:
            client = self._get_ai_client()
            
            created_agents = {}
            
            for role in missing_roles:
                try:
                    # Get system prompt from yaml or use default
                    agent_config = prompts_config.get(role, {})
                    system_prompt = agent_config.get("system_prompt", self._get_default_prompt(role))
                    agent_name = agent_config.get("name", f"RCA {role.replace('_', ' ').title()}")
                    agent_model = agent_config.get("model", model)
                    
                    logger.info(f"Creating agent: {agent_name} (role: {role})")
                    
                    # Create the agent
                    agent = client.agents.create_agent(
                        model=agent_model,
                        name=agent_name,
                        instructions=system_prompt
                    )
                    
                    created_agents[role] = agent.id
                    self.config.agents[role] = agent.id
                    
                    logger.info(f"  ✅ Created: {agent.id}")
                    
                except Exception as e:
                    logger.error(f"  ❌ Failed to create {role}: {e}")
                    continue
            
            logger.info(f"Agent creation complete: {len(created_agents)} created")
            return self.config.agents
            
        except Exception as e:
            logger.error(f"Agent creation failed: {e}")
            raise
    
    def ensure_all_agents(self, model: str = None) -> Dict[str, str]:
        """
        Ensure all 7 RCA agents exist, creating any that are missing.
        
        This is a convenience method that:
        1. Discovers existing agents
        2. Creates any missing agents with proper prompts
        
        Args:
            model: Model deployment to use for new agents
            
        Returns:
            Dict mapping role -> agent_id for all agents
        """
        # First discover existing agents
        self.discover_agents()
        
        # Then create any missing ones
        return self.create_missing_agents(model=model)
    
    def get_missing_agents(self) -> List[str]:
        """Get list of agent roles that are missing."""
        required_roles = list(self.AGENT_ROLE_PATTERNS.keys())
        return [role for role in required_roles if role not in self.config.agents]
    
    def _get_base_url(self) -> str:
        """Extract base OpenAI-compatible URL from endpoint."""
        endpoint = self.endpoint or self.connection_string or ""
        if "/api/projects/" in endpoint:
            # https://<resource>.services.ai.azure.com/api/projects/<project>
            # -> https://<resource>.services.ai.azure.com
            return endpoint.split("/api/projects/")[0]
        return endpoint.rstrip("/")
    
    def _discover_agents_via_rest(self) -> Dict[str, str]:
        """
        Discover agents using REST API (works with API key auth).
        This is the preferred method for API key authentication.
        """
        base_url = self._get_base_url()
        api_version = "2024-07-01-preview"
        url = f"{base_url}/openai/assistants?api-version={api_version}"
        
        headers = {
            "api-key": self.api_key,
            "Content-Type": "application/json"
        }
        
        logger.info(f"Discovering agents via REST API: {base_url}")
        
        try:
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            agents = data.get("data", [])
            
            discovered = {}
            for agent in agents:
                agent_id = agent.get("id", "")
                agent_name = agent.get("name", "")
                
                logger.info(f"Found agent: {agent_name} ({agent_id})")
                
                # Try to match to a role
                role = self._match_agent_role(agent_name)
                if role:
                    discovered[role] = agent_id
                    logger.info(f"  → Matched to role: {role}")
                else:
                    logger.info(f"  → No role match, storing as: {agent_name}")
                    discovered[agent_name] = agent_id
            
            return discovered
            
        except requests.exceptions.RequestException as e:
            logger.error(f"REST API discovery failed: {e}")
            return {}
    
    def _get_ai_client(self):
        """
        Get AIProjectClient using the project endpoint.
        
        Note: If using API key auth, prefer using REST API methods directly
        (like _discover_agents_via_rest) as they don't require SDK.
        """
        # If using API key, we'll use REST API instead of SDK for most operations
        if self.api_key:
            logger.info("API key auth detected - will use REST API for operations")
            return None  # Signal to use REST API methods
        
        # For DefaultAzureCredential, try SDK
        if self.endpoint:
            logger.info(f"Creating AIProjectClient with endpoint: {self.endpoint}")
            try:
                return AIProjectClient(endpoint=self.endpoint, credential=self.credential)
            except TypeError:
                logger.info("AIProjectClient requires subscription/resource group/project parameters; using legacy signature")
                if not (self.subscription_id and self.resource_group and self.project_name):
                    raise ValueError("AZURE_AI_SUBSCRIPTION_ID, AZURE_AI_RESOURCE_GROUP, and AZURE_AI_PROJECT_NAME are required for this SDK version")
                return AIProjectClient(
                    endpoint=self.endpoint,
                    subscription_id=self.subscription_id,
                    resource_group_name=self.resource_group,
                    project_name=self.project_name,
                    credential=self.credential
                )

        raise ValueError("No valid Azure AI configuration found. Set AZURE_AI_ENDPOINT and AZURE_AI_API_KEY.")
    
    def discover_agents(self) -> Dict[str, str]:
        """
        Discover all agents in the AI Foundry project.
        Returns: Dict mapping role -> agent_id
        """
        logger.info("Discovering agents in AI Foundry project...")
        
        # Use REST API if we have an API key (simpler, no SDK issues)
        if self.api_key:
            discovered = self._discover_agents_via_rest()
            self.config.agents = discovered
            return discovered
        
        # Fall back to SDK for credential-based auth
        try:
            client = self._get_ai_client()
            if client is None:
                return {}
            
            # List all agents in the project
            agents = client.agents.list_agents()
            
            discovered = {}
            for agent in agents.data:
                agent_id = agent.id
                agent_name = agent.name or ""
                
                logger.info(f"Found agent: {agent_name} ({agent_id})")
                
                # Try to match to a role
                role = self._match_agent_role(agent_name)
                if role:
                    discovered[role] = agent_id
                    logger.info(f"  → Matched to role: {role}")
                else:
                    logger.info(f"  → No role match, storing as: {agent_name}")
                    discovered[agent_name] = agent_id
            
            self.config.agents = discovered
            return discovered
            
        except Exception as e:
            logger.warning(f"Could not discover agents: {e}")
            return {}
    
    def discover_fabric_connection(self) -> Dict[str, str]:
        """
        Discover Fabric Data Agent connection from project.
        Tries multiple methods to find the Fabric configuration.
        """
        logger.info("Discovering Fabric Data Agent connection...")
        
        fabric_config = {}
        
        # Method 1: Check environment variables (user may have set them)
        if os.getenv("FABRIC_WORKSPACE_ID") and os.getenv("FABRIC_DATA_AGENT_ID"):
            fabric_config = {
                "workspace_id": os.getenv("FABRIC_WORKSPACE_ID"),
                "data_agent_id": os.getenv("FABRIC_DATA_AGENT_ID"),
                "tenant_id": os.getenv("FABRIC_TENANT_ID", "")
            }
            logger.info("Found Fabric config in environment variables")
        
        # Method 2: Try to get from AI Foundry project connections
        if not fabric_config:
            try:
                fabric_config = self._discover_from_project_connections()
            except Exception as e:
                logger.debug(f"Could not discover from project connections: {e}")
        
        # Method 3: Try to get tenant from Azure credential
        if not fabric_config.get("tenant_id"):
            try:
                # Get tenant from token
                token = self.credential.get_token("https://management.azure.com/.default")
                # Tenant ID is often in the subscription context
                fabric_config["tenant_id"] = self._get_tenant_id()
            except:
                pass
        
        if fabric_config:
            self.config.fabric_workspace_id = fabric_config.get("workspace_id", "")
            self.config.fabric_data_agent_id = fabric_config.get("data_agent_id", "")
            self.config.fabric_tenant_id = fabric_config.get("tenant_id", "")
        
        return fabric_config
    
    def _discover_from_project_connections(self) -> Dict[str, str]:
        """Try to discover Fabric connection from AI Foundry project."""
        # This would require Azure Resource Manager API to list connected resources
        # For now, return empty - user needs to provide Fabric config
        return {}
    
    def _get_tenant_id(self) -> str:
        """Get Azure tenant ID."""
        try:
            # Use Azure CLI to get tenant
            import subprocess
            result = subprocess.run(
                ["az", "account", "show", "--query", "tenantId", "-o", "tsv"],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                return result.stdout.strip()
        except:
            pass
        return ""
    
    def discover_model_deployment(self) -> str:
        """Discover available model deployment."""
        logger.info("Discovering model deployment...")
        
        # Default to gpt-4o
        model = os.getenv("AZURE_AI_MODEL_DEPLOYMENT", "gpt-4o")
        self.config.model_deployment = model
        
        return model
    
    def discover_all(self, create_missing: bool = False, model: str = None) -> DiscoveredConfig:
        """
        Run all discovery methods and return complete config.
        
        Args:
            create_missing: If True, create any missing agents automatically
            model: Model deployment to use for new agents
            
        Returns:
            Discovered (and optionally created) configuration
        """
        logger.info("Starting auto-discovery...")
        
        self.discover_agents()
        self.discover_fabric_connection()
        self.discover_model_deployment()
        
        # Check for missing agents
        missing = self.get_missing_agents()
        
        if create_missing and missing:
            logger.info(f"Creating {len(missing)} missing agents...")
            self.create_missing_agents(model=model)
        elif missing:
            logger.info(f"Missing agents (set create_missing=True to auto-create): {missing}")
        
        logger.info(f"Discovery complete: {len(self.config.agents)} agents available")
        return self.config
    
    def print_config(self):
        """Print discovered configuration."""
        print("\n" + "="*60)
        print("📋 DISCOVERED CONFIGURATION")
        print("="*60)
        
        print(f"\n🔷 AI Foundry Project:")
        print(f"   Region: {self.config.region}")
        print(f"   Project: {self.config.project_name}")
        print(f"   Resource Group: {self.config.resource_group}")
        
        print(f"\n🤖 Agents ({len(self.config.agents)}):")
        required_roles = list(self.AGENT_ROLE_PATTERNS.keys())
        for role in required_roles:
            if role in self.config.agents:
                agent_id = self.config.agents[role]
                print(f"   ✅ {role}: {agent_id[:20]}...")
            else:
                print(f"   ❌ {role}: NOT FOUND")
        
        # Show any extra agents that didn't match roles
        extra_agents = {k: v for k, v in self.config.agents.items() if k not in required_roles}
        if extra_agents:
            print(f"\n   Other agents discovered:")
            for name, agent_id in extra_agents.items():
                print(f"   • {name}: {agent_id[:20]}...")
        
        print(f"\n📊 Fabric Data Agent:")
        if self.config.fabric_workspace_id:
            print(f"   Workspace: {self.config.fabric_workspace_id}")
            print(f"   Data Agent: {self.config.fabric_data_agent_id}")
        else:
            print("   ⚠️ Not configured - set FABRIC_WORKSPACE_ID and FABRIC_DATA_AGENT_ID")
        
        print(f"\n🧠 Model: {self.config.model_deployment}")
        
        # Summary
        missing = self.get_missing_agents()
        if missing:
            print(f"\n⚠️  Missing {len(missing)} agents: {', '.join(missing)}")
            print("   Use create_missing=True to auto-create them")
        else:
            print(f"\n✅ All 7 RCA agents available!")
        
        print("="*60 + "\n")


class FabricDataAgentClient:
    """Client for Microsoft Fabric Data Agent (AI Skills)."""
    
    FABRIC_API_BASE = "https://api.fabric.microsoft.com/v1"
    FABRIC_SCOPE = "https://api.fabric.microsoft.com/.default"
    
    def __init__(self, workspace_id: str, agent_id: str):
        self.workspace_id = workspace_id
        self.agent_id = agent_id
        self._credential = DefaultAzureCredential()
        self._session_id = None
    
    def _get_token(self) -> str:
        token = self._credential.get_token(self.FABRIC_SCOPE)
        return token.token
    
    def query(self, question: str, context: str = None) -> Dict[str, Any]:
        """Query the Fabric Data Agent using the AI Skills OpenAI-compatible endpoint."""
        if not self.workspace_id or not self.agent_id:
            return {
                "success": False,
                "error": "Fabric Data Agent not configured"
            }
        
        # Use the AI Skills OpenAI-compatible endpoint
        url = f"{self.FABRIC_API_BASE}/workspaces/{self.workspace_id}/aiskills/{self.agent_id}/aiassistant/openai"
        
        # OpenAI-compatible chat completions format
        messages = []
        if context:
            messages.append({"role": "system", "content": context})
        messages.append({"role": "user", "content": question})
        
        payload = {
            "messages": messages,
            "max_tokens": 4096
        }
        
        headers = {
            "Authorization": f"Bearer {self._get_token()}",
            "Content-Type": "application/json"
        }
        
        try:
            logger.info(f"Querying Fabric Data Agent: {url}")
            response = requests.post(url, headers=headers, json=payload, timeout=120)
            
            if response.status_code == 200:
                result = response.json()
                # OpenAI-compatible response format
                choices = result.get("choices", [])
                if choices:
                    message = choices[0].get("message", {})
                    content = message.get("content", "")
                    return {
                        "success": True,
                        "response": content,
                        "data": result.get("data"),
                        "sql": result.get("sqlQuery"),
                        "raw": result
                    }
                return {
                    "success": True,
                    "response": str(result),
                    "raw": result
                }
            else:
                logger.error(f"Fabric API error: {response.status_code} - {response.text[:500]}")
                return {
                    "success": False,
                    "error": f"HTTP {response.status_code}: {response.text[:200]}"
                }
        except Exception as e:
            logger.error(f"Fabric query exception: {e}")
            return {"success": False, "error": str(e)}
    
    def reset(self):
        self._session_id = None


class AutoDiscoveryOrchestrator:
    """
    Multi-Agent RCA Orchestrator with Auto-Discovery.
    
    Follows your architecture:
    - Orchestrator coordinates
    - Data Retrieval uses Fabric Data Agent
    - Hypothesis Generator creates hypotheses
    - RCA Analyst performs statistical analysis
    - Validator checks quality
    - Insight Synthesizer connects dots
    - Report Generator creates final output
    
    Only requires: AZURE_AI_PROJECT_CONNECTION_STRING
    Everything else is auto-discovered!
    """
    
    def __init__(
        self,
        connection_string: str = None,
        on_phase_update: Callable[[Phase, str], None] = None,
        on_agent_response: Callable[[str, str], None] = None,
        on_data_retrieved: Callable[[str, str], None] = None,
        auto_create_agents: bool = True
    ):
        """
        Initialize orchestrator with auto-discovery.
        
        Args:
            connection_string: AI Foundry connection string (or set env var)
            on_phase_update: Callback for phase changes
            on_agent_response: Callback for agent responses
            on_data_retrieved: Callback for data retrieval
            auto_create_agents: If True, automatically create missing agents
        """
        self.connection_string = connection_string or os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING", "")
        
        if not self.connection_string:
            raise ValueError("AZURE_AI_PROJECT_CONNECTION_STRING is required")
        
        self.on_phase_update = on_phase_update
        self.on_agent_response = on_agent_response
        self.on_data_retrieved = on_data_retrieved
        
        # Auto-discover configuration
        logger.info("Initializing with auto-discovery...")
        self.discovery = ConfigDiscovery(self.connection_string)
        self.config = self.discovery.discover_all(create_missing=auto_create_agents)
        
        # Initialize AI Foundry client
        self.client = self.discovery._get_ai_client()
        
        # Initialize Fabric Data Agent client
        self.fabric_client = FabricDataAgentClient(
            workspace_id=self.config.fabric_workspace_id,
            agent_id=self.config.fabric_data_agent_id
        )
        
        # Track active threads for cleanup
        self._active_threads: List[str] = []
        
        logger.info(f"Orchestrator initialized with {len(self.config.agents)} agents")
    
    def _notify_phase(self, phase: Phase, message: str):
        """Notify about phase change."""
        logger.info(f"Phase: {phase.value} - {message}")
        if self.on_phase_update:
            self.on_phase_update(phase, message)
    
    def _notify_response(self, agent: str, response: str):
        """Notify about agent response."""
        if self.on_agent_response:
            self.on_agent_response(agent, response)
    
    def _notify_data(self, source: str, data: str):
        """Notify about data retrieved."""
        if self.on_data_retrieved:
            self.on_data_retrieved(source, data)
    
    def _get_base_url(self) -> str:
        """Get the base OpenAI URL for REST API calls."""
        endpoint = self.discovery.endpoint or ""
        if "/api/projects/" in endpoint:
            return endpoint.split("/api/projects/")[0]
        return endpoint.rstrip("/")
    
    async def _call_agent_via_rest(
        self,
        agent_id: str,
        message: str,
        agent_role: str = ""
    ) -> str:
        """
        Call an agent using REST API (for API key authentication).
        Uses the OpenAI Assistants API format.
        """
        base_url = self._get_base_url()
        api_key = self.discovery.api_key
        api_version = "2024-07-01-preview"
        
        headers = {
            "api-key": api_key,
            "Content-Type": "application/json"
        }
        
        try:
            # Step 1: Create a thread
            thread_url = f"{base_url}/openai/threads?api-version={api_version}"
            thread_resp = requests.post(thread_url, headers=headers, json={})
            thread_resp.raise_for_status()
            thread_id = thread_resp.json().get("id")
            
            # Step 2: Add message to thread
            msg_url = f"{base_url}/openai/threads/{thread_id}/messages?api-version={api_version}"
            msg_payload = {"role": "user", "content": message}
            msg_resp = requests.post(msg_url, headers=headers, json=msg_payload)
            msg_resp.raise_for_status()
            
            # Step 3: Run the assistant
            run_url = f"{base_url}/openai/threads/{thread_id}/runs?api-version={api_version}"
            run_payload = {"assistant_id": agent_id}
            run_resp = requests.post(run_url, headers=headers, json=run_payload)
            run_resp.raise_for_status()
            run_id = run_resp.json().get("id")
            
            # Step 4: Poll for completion
            status_url = f"{base_url}/openai/threads/{thread_id}/runs/{run_id}?api-version={api_version}"
            for _ in range(120):  # Max 2 minutes
                await asyncio.sleep(1)
                status_resp = requests.get(status_url, headers=headers)
                status_data = status_resp.json()
                status = status_data.get("status")
                
                if status == "completed":
                    break
                elif status in ["failed", "cancelled", "expired"]:
                    error = status_data.get("last_error", {}).get("message", status)
                    raise RuntimeError(f"Run failed: {error}")
            else:
                raise TimeoutError("Agent run timed out")
            
            # Step 5: Get messages
            list_url = f"{base_url}/openai/threads/{thread_id}/messages?api-version={api_version}"
            list_resp = requests.get(list_url, headers=headers)
            list_resp.raise_for_status()
            messages = list_resp.json().get("data", [])
            
            # Find assistant response
            for msg in messages:
                if msg.get("role") == "assistant":
                    content = msg.get("content", [])
                    if content and content[0].get("type") == "text":
                        response = content[0].get("text", {}).get("value", "")
                        self._notify_response(agent_role, response)
                        return response
            
            return "No response from agent"
            
        except Exception as e:
            logger.error(f"REST API agent call failed: {e}")
            raise

    async def _call_agent(
        self,
        agent_role: str,
        message: str,
        timeout: int = 180
    ) -> str:
        """
        Call a specific agent by role.
        
        Args:
            agent_role: Role of the agent (e.g., 'data_retrieval')
            message: Message to send
            timeout: Timeout in seconds
            
        Returns:
            Agent's response
        """
        agent_id = self.config.agents.get(agent_role)
        
        if not agent_id:
            logger.warning(f"Agent not found for role: {agent_role}")
            return await self._call_with_model(message, agent_role)
        
        logger.info(f"Calling agent: {agent_role} ({agent_id})")
        start_time = time.time()
        
        # Use REST API if client is None (API key auth mode)
        if self.client is None:
            return await self._call_agent_via_rest(agent_id, message, agent_role)
        
        # SDK-based approach for credential auth
        try:
            # Create thread
            thread = self.client.agents.create_thread()
            self._active_threads.append(thread.id)
            
            # Send message
            self.client.agents.create_message(
                thread_id=thread.id,
                role=MessageRole.USER,
                content=message
            )
            
            # Run agent
            run = self.client.agents.create_run(
                thread_id=thread.id,
                agent_id=agent_id
            )
            
            # Wait for completion
            while run.status in [RunStatus.QUEUED, RunStatus.IN_PROGRESS]:
                elapsed = time.time() - start_time
                if elapsed > timeout:
                    raise TimeoutError(f"Agent {agent_role} timed out")
                
                await asyncio.sleep(1)
                run = self.client.agents.get_run(
                    thread_id=thread.id,
                    run_id=run.id
                )
            
            # Get response
            if run.status == RunStatus.COMPLETED:
                messages = self.client.agents.list_messages(thread_id=thread.id)
                for msg in messages.data:
                    if msg.role == MessageRole.ASSISTANT:
                        response = msg.content[0].text.value
                        
                        # Cleanup
                        self.client.agents.delete_thread(thread.id)
                        self._active_threads.remove(thread.id)
                        
                        duration = int((time.time() - start_time) * 1000)
                        logger.info(f"Agent {agent_role} completed in {duration}ms")
                        
                        self._notify_response(agent_role, response)
                        return response
            
            raise RuntimeError(f"Agent run failed: {run.status}")
            
        except Exception as e:
            logger.error(f"Agent {agent_role} failed: {e}")
            raise
    
    async def _call_with_model(self, message: str, context: str = "") -> str:
        """Call the model directly when no specific agent is available."""
        logger.info(f"Using model directly for: {context}")
        
        # Use REST API for API key auth
        if self.client is None:
            base_url = self._get_base_url()
            api_key = self.discovery.api_key
            model = self.config.model_deployment or "gpt-4o"
            
            url = f"{base_url}/openai/deployments/{model}/chat/completions?api-version=2024-07-01-preview"
            headers = {"api-key": api_key, "Content-Type": "application/json"}
            payload = {
                "messages": [
                    {"role": "system", "content": f"You are a helpful assistant for {context}."},
                    {"role": "user", "content": message}
                ],
                "max_tokens": 4096
            }
            
            response = requests.post(url, headers=headers, json=payload, timeout=120)
            response.raise_for_status()
            result = response.json()
            return result.get("choices", [{}])[0].get("message", {}).get("content", "No response")
        
        # SDK approach
        agent = self.client.agents.create_agent(
            model=self.config.model_deployment,
            name=f"temp-{context}",
            instructions=f"You are a helpful assistant for {context}."
        )
        
        try:
            thread = self.client.agents.create_thread()
            
            self.client.agents.create_message(
                thread_id=thread.id,
                role=MessageRole.USER,
                content=message
            )
            
            run = self.client.agents.create_run(
                thread_id=thread.id,
                agent_id=agent.id
            )
            
            # Wait
            while run.status in [RunStatus.QUEUED, RunStatus.IN_PROGRESS]:
                await asyncio.sleep(1)
                run = self.client.agents.get_run(thread_id=thread.id, run_id=run.id)
            
            if run.status == RunStatus.COMPLETED:
                messages = self.client.agents.list_messages(thread_id=thread.id)
                for msg in messages.data:
                    if msg.role == MessageRole.ASSISTANT:
                        return msg.content[0].text.value
            
            return f"Failed to get response: {run.status}"
            
        finally:
            # Cleanup
            try:
                self.client.agents.delete_thread(thread.id)
                self.client.agents.delete_agent(agent.id)
            except:
                pass
    
    async def _query_fabric(self, question: str, state: InvestigationState) -> str:
        """
        Query for business data.
        
        Note: When the data_retrieval agent has the Fabric Data Agent tool attached
        in Azure AI Foundry, it will automatically use that tool. We don't need
        to call the Fabric API directly.
        """
        logger.info(f"Data query: {question[:80]}...")
        state.data_queries += 1
        
        # The data_retrieval agent has the Fabric tool - just ask it directly
        if "data_retrieval" in self.config.agents:
            try:
                response = await self._call_agent("data_retrieval", question)
                self._notify_data("Data Retrieval Agent", f"Q: {question}\nA: {response[:500]}")
                return response
            except Exception as e:
                logger.warning(f"Data retrieval agent failed: {e}")
                return f"Data query failed: {e}"
        
        # Fallback: try direct Fabric client if configured
        if self.fabric_client and self.fabric_client.workspace_id:
            context = f"RCA Investigation: {state.question}"
            result = self.fabric_client.query(question, context)
            
            if result.get("success"):
                response = result.get("response", "No data returned")
                self._notify_data("Fabric Data Agent", f"Q: {question}\nA: {response[:500]}")
                return response
            else:
                error = result.get("error", "Unknown error")
                logger.warning(f"Fabric query failed: {error}")
                return f"Data query failed: {error}"
        
        return "No data source available"
    
    async def investigate(
        self,
        question: str,
        context: str = "",
        skip_validation: bool = False,
        skip_synthesis: bool = False
    ) -> Dict[str, Any]:
        """
        Run a full RCA investigation following your architecture.
        
        Flow:
        1. Data Retrieval Agent → Fabric Data Agent
        2. Hypothesis Generator → Creates hypotheses
        3. RCA Analyst → Statistical analysis
        4. Validator → Quality checks (optional)
        5. Insight Synthesizer → Connect dots (optional)
        6. Report Generator → Final report
        
        Args:
            question: Business question to investigate
            context: Additional context
            skip_validation: Skip validation phase
            skip_synthesis: Skip synthesis phase
            
        Returns:
            Investigation results
        """
        state = InvestigationState(
            investigation_id=str(uuid.uuid4())[:8],
            question=question
        )
        
        logger.info(f"Starting investigation: {state.investigation_id}")
        logger.info(f"Question: {question}")
        
        try:
            # ================================================================
            # PHASE 1: DATA RETRIEVAL
            # The Data Retrieval Agent has the Fabric tool attached -
            # it will automatically query Fabric when needed!
            # ================================================================
            self._notify_phase(Phase.DATA_RETRIEVAL, "Retrieving data from Fabric...")
            state.current_phase = Phase.DATA_RETRIEVAL
            phase_start = time.time()
            
            # Let the data retrieval agent (with Fabric tool) gather the data
            data_prompt = f"""
You are investigating: "{question}"

Please retrieve and analyze the relevant business data to understand this issue.
Query the data to find:
1. The key metrics involved and their current values vs baseline
2. Breakdown by main dimensions (product, region, channel, customer segment, etc.)
3. Trends over recent time periods
4. Any anomalies or significant changes

Provide a structured summary of the data you find.
"""
            
            data_summary = await self._call_agent("data_retrieval", data_prompt)
            state.raw_data["summary"] = data_summary
            self._notify_data("Data Retrieval Agent", data_summary[:1000])
            
            state.phase_timings["data_retrieval"] = int((time.time() - phase_start) * 1000)
            
            # ================================================================
            # PHASE 2: HYPOTHESIS GENERATION
            # ================================================================
            self._notify_phase(Phase.HYPOTHESIS_GENERATION, "Generating hypotheses...")
            state.current_phase = Phase.HYPOTHESIS_GENERATION
            phase_start = time.time()
            
            hypothesis_prompt = f"""
            Investigation Question: {question}
            
            Available Data:
            {state.raw_data.get('summary', 'No data available')[:3000]}
            
            Generate 5-10 testable hypotheses using these frameworks:
            - 5 Whys analysis
            - Fishbone (Ishikawa) diagram thinking
            - Mix/Volume/Rate decomposition
            
            For each hypothesis:
            1. Clear statement
            2. Category (mix/volume/rate/temporal/operational/external)
            3. How to test it
            4. Prior probability (high/medium/low)
            """
            
            if "hypothesis_generator" in self.config.agents:
                hypothesis_response = await self._call_agent("hypothesis_generator", hypothesis_prompt)
            else:
                hypothesis_response = await self._call_with_model(hypothesis_prompt, "hypothesis generation")
            
            state.hypotheses.append({"response": hypothesis_response})
            state.phase_timings["hypothesis_generation"] = int((time.time() - phase_start) * 1000)
            
            # ================================================================
            # PHASE 3: RCA ANALYSIS
            # ================================================================
            self._notify_phase(Phase.ANALYSIS, "Performing statistical analysis...")
            state.current_phase = Phase.ANALYSIS
            phase_start = time.time()
            
            analysis_prompt = f"""
            Perform Root Cause Analysis for: "{question}"
            
            Hypotheses to test:
            {state.hypotheses[0].get('response', '')[:2000]}
            
            Data available:
            {state.raw_data.get('summary', 'No data available')[:2000]}
            
            Apply these analysis methods:
            1. Pareto Analysis - identify vital few (80/20)
            2. Contribution Analysis - decompose by volume/mix/rate
            3. Anomaly Detection - find statistical outliers
            4. Trend Analysis - identify change points
            
            Quantify all findings with specific numbers and percentages.
            Rank root causes by their contribution to the issue.
            """
            
            if "rca_analyst" in self.config.agents:
                analysis_response = await self._call_agent("rca_analyst", analysis_prompt)
            else:
                analysis_response = await self._call_with_model(analysis_prompt, "RCA analysis")
            
            state.analysis_results.append({"response": analysis_response})
            state.phase_timings["analysis"] = int((time.time() - phase_start) * 1000)
            
            # ================================================================
            # PHASE 4: VALIDATION (Optional)
            # ================================================================
            if not skip_validation and "validator" in self.config.agents:
                self._notify_phase(Phase.VALIDATION, "Validating findings...")
                state.current_phase = Phase.VALIDATION
                phase_start = time.time()
                
                validation_prompt = f"""
                Validate the following RCA findings for: "{question}"
                
                Analysis Results:
                {state.analysis_results[0].get('response', '')[:2500]}
                
                Check for:
                1. Data quality issues (sample size, completeness)
                2. Logical reasoning (no fallacies)
                3. Statistical validity (confidence levels)
                4. Causation vs correlation
                5. Potential biases
                
                Provide a validation score and any concerns.
                """
                
                validation_response = await self._call_agent("validator", validation_prompt)
                state.validation_results = {"response": validation_response}
                state.phase_timings["validation"] = int((time.time() - phase_start) * 1000)
            
            # ================================================================
            # PHASE 5: INSIGHT SYNTHESIS (Optional)
            # ================================================================
            if not skip_synthesis and "insight_synthesizer" in self.config.agents:
                self._notify_phase(Phase.SYNTHESIS, "Synthesizing insights...")
                state.current_phase = Phase.SYNTHESIS
                phase_start = time.time()
                
                synthesis_prompt = f"""
                Synthesize higher-order insights from this RCA: "{question}"
                
                Analysis Findings:
                {state.analysis_results[0].get('response', '')[:2000]}
                
                Validation Notes:
                {state.validation_results.get('response', 'N/A')[:500]}
                
                Perform synthesis at these levels:
                1. Pattern Recognition - what patterns exist?
                2. Theme Identification - what connects them?
                3. Implication Mapping - what does this mean?
                4. Strategic Insight - what opportunity/threat?
                
                Surface the "aha moments" and strategic implications.
                """
                
                insights_response = await self._call_agent("insight_synthesizer", synthesis_prompt)
                state.insights = insights_response
                state.phase_timings["synthesis"] = int((time.time() - phase_start) * 1000)
            
            # ================================================================
            # PHASE 6: REPORT GENERATION
            # ================================================================
            self._notify_phase(Phase.REPORTING, "Generating executive report...")
            state.current_phase = Phase.REPORTING
            phase_start = time.time()
            
            report_prompt = f"""
            Generate an executive RCA report for: "{question}"
            
            Key Findings:
            {state.analysis_results[0].get('response', '')[:2500]}
            
            Insights:
            {state.insights[:1000] if state.insights else 'N/A'}
            
            Create a report with this structure:
            1. **Executive Summary** (2-3 sentences, bottom line first)
            2. **Root Causes** (ranked by impact with percentages)
            3. **Supporting Evidence** (key data points)
            4. **Recommendations**
               - Immediate actions
               - Short-term improvements
               - Areas to investigate further
            5. **Confidence & Caveats**
            
            Be specific with numbers. Focus on actionable insights.
            """
            
            if "report_generator" in self.config.agents:
                report_response = await self._call_agent("report_generator", report_prompt)
            else:
                report_response = await self._call_with_model(report_prompt, "report generation")
            
            state.final_report = report_response
            state.phase_timings["reporting"] = int((time.time() - phase_start) * 1000)
            
            # ================================================================
            # COMPLETE
            # ================================================================
            state.current_phase = Phase.COMPLETE
            self._notify_phase(Phase.COMPLETE, "Investigation complete!")
            
            total_time = sum(state.phase_timings.values())
            
            return {
                "status": "completed",
                "investigation_id": state.investigation_id,
                "question": question,
                "report": state.final_report,
                "insights": state.insights,
                "hypotheses": state.hypotheses[0].get("response", "") if state.hypotheses else "",
                "analysis": state.analysis_results[0].get("response", "") if state.analysis_results else "",
                "validation": state.validation_results.get("response", ""),
                "data_queries": state.data_queries,
                "phase_timings": state.phase_timings,
                "total_time_ms": total_time,
                "agents_used": list(self.config.agents.keys()),
                "errors": state.errors
            }
            
        except Exception as e:
            logger.error(f"Investigation failed: {e}", exc_info=True)
            return {
                "status": "failed",
                "investigation_id": state.investigation_id,
                "question": question,
                "error": str(e),
                "phase_failed": state.current_phase.value,
                "phase_timings": state.phase_timings,
                "errors": state.errors + [str(e)]
            }
        finally:
            self.cleanup()
    
    def cleanup(self):
        """Clean up resources."""
        for thread_id in self._active_threads:
            try:
                self.client.agents.delete_thread(thread_id)
            except:
                pass
        self._active_threads.clear()
        self.fabric_client.reset()
    
    def get_config(self) -> DiscoveredConfig:
        """Get discovered configuration."""
        return self.config
    
    def print_config(self):
        """Print discovered configuration."""
        self.discovery.print_config()


# ============================================================================
# CONVENIENCE FUNCTIONS
# ============================================================================

async def run_auto_investigation(
    question: str,
    connection_string: str = None,
    verbose: bool = True,
    auto_create_agents: bool = True
) -> Dict[str, Any]:
    """
    Run an RCA investigation with auto-discovery.
    
    Args:
        question: Business question
        connection_string: AI Foundry connection string (optional if env var set)
        verbose: Print progress
        auto_create_agents: Automatically create missing agents
        
    Returns:
        Investigation results
    """
    def on_phase(phase: Phase, message: str):
        if verbose:
            print(f"📊 {phase.value.upper()}: {message}")
    
    def on_response(agent: str, response: str):
        if verbose:
            print(f"   🤖 {agent}: {response[:100]}...")
    
    def on_data(source: str, data: str):
        if verbose:
            print(f"   📈 {source}: {data[:150]}...")
    
    orchestrator = AutoDiscoveryOrchestrator(
        connection_string=connection_string,
        on_phase_update=on_phase,
        on_agent_response=on_response,
        on_data_retrieved=on_data,
        auto_create_agents=auto_create_agents
    )
    
    if verbose:
        orchestrator.print_config()
    
    return await orchestrator.investigate(question)


def discover_config(connection_string: str = None, create_missing: bool = False) -> DiscoveredConfig:
    """
    Just discover and return configuration without running investigation.
    
    Args:
        connection_string: AI Foundry connection string
        create_missing: If True, create missing agents
        
    Returns:
        Discovered configuration
    """
    discovery = ConfigDiscovery(connection_string or os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING", ""))
    return discovery.discover_all(create_missing=create_missing)


# ============================================================================
# CLI
# ============================================================================

if __name__ == "__main__":
    import sys
    
    print("\n🔍 Auto-Discovery RCA Orchestrator")
    print("="*50)
    
    # Check for connection string
    conn_str = os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING")
    if not conn_str:
        print("\n❌ AZURE_AI_PROJECT_CONNECTION_STRING not set")
        print("   Please set this environment variable and try again.")
        sys.exit(1)
    
    # Check for flags
    auto_create = "--create-agents" in sys.argv or "-c" in sys.argv
    discover_only = "--discover" in sys.argv or "-d" in sys.argv
    
    # Filter out flags from args
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    
    if discover_only:
        # Just discover and show config
        print("\n📋 Discovery Mode")
        discovery = ConfigDiscovery(conn_str)
        config = discovery.discover_all(create_missing=auto_create)
        discovery.print_config()
        
        if auto_create:
            print("✅ Auto-created missing agents")
        
        sys.exit(0)
    
    # Get question
    if args:
        question = " ".join(args)
    else:
        question = "What factors are affecting revenue performance?"
    
    print(f"\n📊 Question: {question}")
    if auto_create:
        print("🔧 Auto-create missing agents: ENABLED")
    print()
    
    # Run investigation
    result = asyncio.run(run_auto_investigation(
        question, 
        verbose=True,
        auto_create_agents=auto_create
    ))
    
    print("\n" + "="*60)
    print("📊 FINAL REPORT")
    print("="*60)
    print(result.get("report", "No report generated"))
