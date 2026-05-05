"""
Multi-Agent RCA System
=====================

Production-grade Root Cause Analysis using Azure AI Foundry agents.
"""

from .rca_agent import RCAAgent, RCAContext, RCAResult, RootCause
from .multi_agent_framework import (
    AgentRole,
    AgentMessage,
    MessageType,
    TaskStatus,
    TaskPriority,
    TaskResult,
    InvestigationContext,
    BaseAgent,
    DataRetrievalAgent,
    HypothesisAgent,
    RCAAnalystAgent,
    ReportGeneratorAgent,
    ValidatorAgent,
    InsightSynthesizerAgent
)
from .orchestrator import MultiAgentOrchestrator, run_investigation
from .databricks_agent_orchestrator import (
    DatabricksAgentOrchestrator,
    run_simple_investigation,
    Phase
)
from .auto_discovery_orchestrator import (
    AutoDiscoveryOrchestrator,
    ConfigDiscovery,
    DiscoveredConfig,
    run_auto_investigation,
    discover_config
)
from .observability import (
    ObservabilityManager,
    StructuredLogger,
    MetricsCollector,
    InvestigationTracer
)

__all__ = [
    # Single agent
    "RCAAgent",
    "RCAContext",
    "RCAResult",
    "RootCause",
    
    # Multi-agent framework
    "AgentRole",
    "AgentMessage",
    "MessageType",
    "TaskStatus",
    "TaskPriority",
    "TaskResult",
    "InvestigationContext",
    "BaseAgent",
    "DataRetrievalAgent",
    "HypothesisAgent",
    "RCAAnalystAgent",
    "ReportGeneratorAgent",
    "ValidatorAgent",
    "InsightSynthesizerAgent",
    
    # Orchestration
    "MultiAgentOrchestrator",
    "run_investigation",
    
    # Simplified Databricks SQL orchestration
    "DatabricksAgentOrchestrator",
    "run_simple_investigation",
    "Phase",
    
    # Auto-Discovery orchestration (RECOMMENDED)
    "AutoDiscoveryOrchestrator",
    "ConfigDiscovery",
    "DiscoveredConfig",
    "run_auto_investigation",
    "discover_config",
    
    # Observability
    "ObservabilityManager",
    "StructuredLogger",
    "MetricsCollector",
    "InvestigationTracer"
]
