"""
Integration Modules
===================

This package contains integration modules for various AI analysis tools:
- RCA Agent: Root cause analysis
- Deep Research: AI-powered research and knowledge discovery (c:\DeepResearch)
- Grafiti: Graph-based knowledge management (c:\Grafiti)
- SharePoint: Enterprise document workflows (future)
"""

from .unified_orchestrator import UnifiedOrchestrator, IntegrationConfig
from .deep_research_client import DeepResearchClient
from .grafiti_client import GrafitiClient
from .sharepoint_agent import SharePointAgent

__all__ = [
    'UnifiedOrchestrator',
    'IntegrationConfig',
    'DeepResearchClient',
    'GrafitiClient',
    'SharePointAgent'
]
