"""
Agent Registry
==============

Manages the mapping between agent roles and their IDs in Azure AI Foundry.
Provides discovery, creation, and lookup capabilities.
"""

import logging
from typing import Dict, Optional, List
from dataclasses import dataclass, field

from src.clients.azure_ai_client import AzureAIClient
from src.config.settings import settings

logger = logging.getLogger(__name__)


# Agent role definitions with their expected names and default prompts
AGENT_DEFINITIONS = {
    "orchestrator": {
        "names": ["rcaorchestratoragent", "orchestrator", "coordinator"],
        "display_name": "RCAOrchestratorAgent",
        "description": "Coordinates the RCA investigation flow",
        "prompt": """You are the master orchestrator for Root Cause Analysis investigations.
Coordinate analysis agents, guide the investigation flow, and ensure comprehensive coverage."""
    },
    "data_retrieval": {
        "names": ["dataretrivalspecialist", "dataretrieval", "data"],
        "display_name": "DataRetrivalSpecialist", 
        "description": "Retrieves and structures business data",
        "prompt": """You are a Data Retrieval Specialist responsible for querying business data.
Extract, structure, and summarize data for RCA investigations using the Fabric Data Agent tool."""
    },
    "hypothesis_generator": {
        "names": ["hypothesisagent", "hypothesis", "hypothesisgenerator"],
        "display_name": "HypothesisAgent",
        "description": "Generates testable hypotheses",
        "prompt": """You are a Hypothesis Generator for RCA investigations.
Use 5 Whys, Fishbone diagrams, and Mix/Volume/Rate decomposition to generate testable hypotheses."""
    },
    "rca_analyst": {
        "names": ["rcaanalystagent", "rcaanalyst", "analyst"],
        "display_name": "RCAAnalystAgent",
        "description": "Performs statistical analysis",
        "prompt": """You are an RCA Analyst performing statistical analysis.
Apply Pareto analysis, contribution analysis, anomaly detection, and trend analysis."""
    },
    "validator": {
        "names": ["validationagent", "validator", "quality"],
        "display_name": "ValidationAgent",
        "description": "Validates analysis quality",
        "prompt": """You are a Quality Validator for RCA findings.
Check for data quality issues, logical fallacies, and statistical validity."""
    },
    "insight_synthesizer": {
        "names": ["insightsynthesizer", "synthesizer", "insight"],
        "display_name": "InsightSynthesizer",
        "description": "Synthesizes insights across analyses",
        "prompt": """You are an Insight Synthesizer connecting dots across analyses.
Identify patterns, themes, and strategic implications."""
    },
    "report_generator": {
        "names": ["executivereportgenerator", "reportgenerator", "report"],
        "display_name": "ExecutiveReportGenerator",
        "description": "Generates executive reports",
        "prompt": """You are a Report Generator creating executive RCA summaries.
Structure findings with executive summary, ranked root causes, and recommendations."""
    }
}


@dataclass
class AgentRegistry:
    """
    Registry for managing RCA agents.
    
    Provides:
    - Discovery of existing agents from Azure AI Foundry
    - Role-to-ID mapping
    - Creation of missing agents
    """
    
    agents: Dict[str, str] = field(default_factory=dict)  # role -> agent_id
    client: AzureAIClient = field(default_factory=AzureAIClient)
    
    def discover(self) -> Dict[str, str]:
        """
        Discover all agents in the Azure AI Foundry project.
        
        Returns:
            Dict mapping role name to agent ID
        """
        logger.info("Discovering agents...")
        
        try:
            agents = self.client.list_agents()
            
            for agent in agents:
                agent_id = agent.get("id", "")
                agent_name = agent.get("name", "").lower().replace("-", "").replace("_", "")
                
                # Match agent name to role
                role = self._match_role(agent_name)
                if role:
                    self.agents[role] = agent_id
                    logger.info(f"  Found: {role} -> {agent_id[:20]}...")
                    
            logger.info(f"Discovered {len(self.agents)} agents")
            return self.agents
            
        except Exception as e:
            logger.error(f"Discovery failed: {e}")
            return {}
    
    def _match_role(self, agent_name: str) -> Optional[str]:
        """Match an agent name to a role."""
        agent_name = agent_name.lower().replace("-", "").replace("_", "")
        
        for role, definition in AGENT_DEFINITIONS.items():
            if agent_name in definition["names"]:
                return role
                
        return None
    
    def get_agent_id(self, role: str) -> Optional[str]:
        """Get agent ID for a role."""
        return self.agents.get(role)
    
    def get_missing_roles(self) -> List[str]:
        """Get list of roles that don't have agents."""
        return [role for role in AGENT_DEFINITIONS if role not in self.agents]
    
    def create_missing_agents(self, model: str = None) -> Dict[str, str]:
        """
        Create any missing agents.
        
        Args:
            model: Model deployment to use
            
        Returns:
            Dict of newly created role -> agent_id
        """
        model = model or settings.azure_ai.model_deployment
        created = {}
        
        for role in self.get_missing_roles():
            definition = AGENT_DEFINITIONS[role]
            
            try:
                agent = self.client.create_agent(
                    name=definition["display_name"],
                    instructions=definition["prompt"],
                    model=model
                )
                
                self.agents[role] = agent["id"]
                created[role] = agent["id"]
                logger.info(f"Created agent: {role} -> {agent['id']}")
                
            except Exception as e:
                logger.error(f"Failed to create {role}: {e}")
                
        return created
    
    def ensure_all_agents(self, model: str = None) -> Dict[str, str]:
        """
        Ensure all required agents exist, creating missing ones.
        
        Args:
            model: Model deployment to use for new agents
            
        Returns:
            Complete dict of role -> agent_id
        """
        self.discover()
        self.create_missing_agents(model)
        return self.agents
    
    def summary(self) -> str:
        """Get a summary of registered agents."""
        lines = ["Registered Agents:"]
        
        for role in AGENT_DEFINITIONS:
            agent_id = self.agents.get(role)
            status = f"✅ {agent_id[:20]}..." if agent_id else "❌ Missing"
            lines.append(f"  {role}: {status}")
            
        return "\n".join(lines)
