"""
Fabric Data Agent Integration Tool
Connects to Microsoft Fabric Data Agent for natural language data queries
"""

import os
import json
import logging
from typing import Optional, Dict, Any
from dataclasses import dataclass

import requests
from azure.identity import DefaultAzureCredential, ClientSecretCredential
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)


@dataclass
class FabricDataAgentConfig:
    """Configuration for Fabric Data Agent."""
    workspace_id: str
    agent_id: str
    tenant_id: str
    client_id: Optional[str] = None
    client_secret: Optional[str] = None
    use_managed_identity: bool = False


class FabricDataAgentClient:
    """
    Client for Microsoft Fabric Data Agent.
    
    Fabric Data Agents provide natural language interfaces to your semantic models,
    enabling conversational data queries without writing SQL.
    """
    
    FABRIC_API_BASE = "https://api.fabric.microsoft.com/v1"
    FABRIC_SCOPE = "https://api.fabric.microsoft.com/.default"
    
    def __init__(self, config: Optional[FabricDataAgentConfig] = None):
        """
        Initialize Fabric Data Agent client.
        
        Args:
            config: Configuration object. If None, loads from environment.
        """
        if config is None:
            config = self._load_config_from_env()
        
        self.config = config
        self._credential = self._create_credential()
        self._token = None
        self._session_id = None
        
        logger.info(f"Fabric Data Agent client initialized for workspace: {config.workspace_id}")
    
    def _load_config_from_env(self) -> FabricDataAgentConfig:
        """Load configuration from environment variables."""
        return FabricDataAgentConfig(
            workspace_id=os.getenv("FABRIC_WORKSPACE_ID", ""),
            agent_id=os.getenv("FABRIC_DATA_AGENT_ID", ""),
            tenant_id=os.getenv("FABRIC_TENANT_ID", ""),
            client_id=os.getenv("FABRIC_CLIENT_ID"),
            client_secret=os.getenv("FABRIC_CLIENT_SECRET"),
            use_managed_identity=os.getenv("FABRIC_USE_MANAGED_IDENTITY", "false").lower() == "true"
        )
    
    def _create_credential(self):
        """Create Azure credential based on configuration."""
        if self.config.use_managed_identity:
            return DefaultAzureCredential()
        elif self.config.client_id and self.config.client_secret:
            return ClientSecretCredential(
                tenant_id=self.config.tenant_id,
                client_id=self.config.client_id,
                client_secret=self.config.client_secret
            )
        else:
            return DefaultAzureCredential()
    
    def _get_access_token(self) -> str:
        """Get access token for Fabric API."""
        token = self._credential.get_token(self.FABRIC_SCOPE)
        return token.token
    
    def _get_headers(self) -> Dict[str, str]:
        """Get HTTP headers with authentication."""
        token = self._get_access_token()
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
    
    def query(
        self,
        question: str,
        context: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Send a natural language query to the Fabric Data Agent.
        
        Args:
            question: Natural language question about your data
            context: Additional context to help the agent
            session_id: Session ID for multi-turn conversations
            
        Returns:
            Response from the Data Agent including data and insights
        """
        logger.info(f"Querying Fabric Data Agent: {question[:100]}...")
        
        url = f"{self.FABRIC_API_BASE}/workspaces/{self.config.workspace_id}/dataAgents/{self.config.agent_id}/chat"
        
        # Build message
        messages = []
        
        if context:
            messages.append({
                "role": "system",
                "content": context
            })
        
        messages.append({
            "role": "user",
            "content": question
        })
        
        payload = {
            "messages": messages
        }
        
        if session_id:
            payload["sessionId"] = session_id
        
        try:
            response = requests.post(
                url,
                headers=self._get_headers(),
                json=payload,
                timeout=120  # Data queries can take time
            )
            
            if response.status_code == 200:
                result = response.json()
                
                # Store session ID for multi-turn
                if "sessionId" in result:
                    self._session_id = result["sessionId"]
                
                logger.info("Fabric Data Agent query successful")
                return {
                    "success": True,
                    "response": result.get("response", result),
                    "session_id": result.get("sessionId"),
                    "data": result.get("data"),
                    "sql_query": result.get("sqlQuery"),  # If agent exposes the generated SQL
                    "metadata": result.get("metadata", {})
                }
            else:
                logger.error(f"Fabric Data Agent error: {response.status_code} - {response.text}")
                return {
                    "success": False,
                    "error": f"HTTP {response.status_code}: {response.text}",
                    "status_code": response.status_code
                }
                
        except requests.RequestException as e:
            logger.error(f"Request failed: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def get_capabilities(self) -> Dict[str, Any]:
        """
        Get the capabilities and schema of the Data Agent.
        
        Returns:
            Information about what the agent can answer
        """
        url = f"{self.FABRIC_API_BASE}/workspaces/{self.config.workspace_id}/dataAgents/{self.config.agent_id}"
        
        try:
            response = requests.get(
                url,
                headers=self._get_headers(),
                timeout=30
            )
            
            if response.status_code == 200:
                return {
                    "success": True,
                    "capabilities": response.json()
                }
            else:
                return {
                    "success": False,
                    "error": f"HTTP {response.status_code}"
                }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def continue_conversation(self, question: str) -> Dict[str, Any]:
        """
        Continue a multi-turn conversation with the agent.
        
        Args:
            question: Follow-up question
            
        Returns:
            Response from the Data Agent
        """
        if not self._session_id:
            return self.query(question)
        
        return self.query(question, session_id=self._session_id)
    
    def reset_session(self):
        """Reset the conversation session."""
        self._session_id = None


# ==============================================================================
# TOOL FUNCTION FOR MULTI-AGENT SYSTEM
# ==============================================================================

# Global client instance
_fabric_client: Optional[FabricDataAgentClient] = None


def get_fabric_client() -> FabricDataAgentClient:
    """Get or create Fabric Data Agent client."""
    global _fabric_client
    if _fabric_client is None:
        _fabric_client = FabricDataAgentClient()
    return _fabric_client


def query_fabric_data_agent(
    question: str,
    context: Optional[Any] = None,  # InvestigationContext from multi-agent
    additional_context: Optional[str] = None
) -> str:
    """
    Query Fabric Data Agent for business data.
    
    This tool connects to Microsoft Fabric's Data Agent to retrieve business data
    using natural language. The Data Agent understands your semantic model and
    can answer questions like:
    
    - "What were total sales by territory last quarter?"
    - "Show me top 10 products by revenue"
    - "Compare this month vs last month by category"
    - "Which customers have the highest order values?"
    
    Args:
        question: Natural language question about business data
        context: Investigation context (passed by orchestrator)
        additional_context: Additional context to help the agent
        
    Returns:
        JSON string with the agent's response including data and insights
    """
    logger.info(f"Fabric Data Agent tool called: {question}")
    
    try:
        client = get_fabric_client()
        
        # Build context from investigation
        ctx_string = additional_context or ""
        if context and hasattr(context, 'question'):
            ctx_string = f"Investigation: {context.question}. {ctx_string}"
        
        result = client.query(question, context=ctx_string if ctx_string else None)
        
        return json.dumps(result, default=str)
        
    except Exception as e:
        logger.error(f"Fabric Data Agent tool failed: {e}")
        return json.dumps({
            "success": False,
            "error": str(e)
        })


def list_fabric_agent_capabilities(context: Optional[Any] = None) -> str:
    """
    Get capabilities of the Fabric Data Agent.
    
    Returns information about what questions the Data Agent can answer
    and what data it has access to.
    
    Returns:
        JSON string with agent capabilities
    """
    try:
        client = get_fabric_client()
        result = client.get_capabilities()
        return json.dumps(result, default=str)
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        })


# ==============================================================================
# ALTERNATIVE: DIRECT SQL FALLBACK
# ==============================================================================

def query_fabric_sql_fallback(
    question: str,
    context: Optional[Any] = None
) -> str:
    """
    Fallback to direct SQL if Fabric Data Agent is not available.
    
    This uses the SQL query tool to answer questions when the Data Agent
    is not configured or not available.
    """
    from src.tools.sql_query_tool import execute_sql_query
    
    # Map common questions to SQL (simplified)
    question_lower = question.lower()
    
    prefix = os.getenv("FABRIC_TABLE_PREFIX", "adventureworks_")
    
    if "territory" in question_lower and "revenue" in question_lower:
        query = f"""
        SELECT 
            st.Name as territory,
            st.[Group] as region,
            SUM(soh.TotalDue) as revenue,
            COUNT(DISTINCT soh.SalesOrderID) as order_count
        FROM {prefix}salesorderheader soh
        JOIN {prefix}salesterritory st ON soh.TerritoryID = st.TerritoryID
        GROUP BY st.Name, st.[Group]
        ORDER BY revenue DESC
        """
    elif "product" in question_lower and "revenue" in question_lower:
        query = f"""
        SELECT TOP 20
            p.Name as product,
            pc.Name as category,
            SUM(sod.LineTotal) as revenue,
            SUM(sod.OrderQty) as units_sold
        FROM {prefix}salesorderdetail sod
        JOIN {prefix}product p ON sod.ProductID = p.ProductID
        JOIN {prefix}productsubcategory ps ON p.ProductSubcategoryID = ps.ProductSubcategoryID
        JOIN {prefix}productcategory pc ON ps.ProductCategoryID = pc.ProductCategoryID
        GROUP BY p.Name, pc.Name
        ORDER BY revenue DESC
        """
    elif "category" in question_lower:
        query = f"""
        SELECT 
            pc.Name as category,
            SUM(sod.LineTotal) as revenue,
            COUNT(DISTINCT sod.SalesOrderID) as order_count,
            AVG(sod.UnitPrice) as avg_unit_price
        FROM {prefix}salesorderdetail sod
        JOIN {prefix}product p ON sod.ProductID = p.ProductID
        JOIN {prefix}productsubcategory ps ON p.ProductSubcategoryID = ps.ProductSubcategoryID
        JOIN {prefix}productcategory pc ON ps.ProductCategoryID = pc.ProductCategoryID
        GROUP BY pc.Name
        ORDER BY revenue DESC
        """
    else:
        # Generic revenue summary
        query = f"""
        SELECT 
            YEAR(OrderDate) as year,
            MONTH(OrderDate) as month,
            SUM(TotalDue) as revenue,
            COUNT(*) as order_count,
            AVG(TotalDue) as avg_order_value
        FROM {prefix}salesorderheader
        GROUP BY YEAR(OrderDate), MONTH(OrderDate)
        ORDER BY year, month
        """
    
    return execute_sql_query(query)
