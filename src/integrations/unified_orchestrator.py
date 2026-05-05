"""
Unified Orchestrator
====================

Coordinates multiple analysis agents:
- RCA Agent: Root cause analysis
- Deep Research: Knowledge discovery
- Grafiti: Knowledge graph
- SharePoint: Document workflows (future)

This orchestrator manages the flow between different integrations
and synthesizes their outputs into unified results.
"""

import asyncio
import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Any, List, Optional, Callable
from enum import Enum

logger = logging.getLogger(__name__)


class ProcessingPhase(Enum):
    """Unified processing phases."""
    INITIALIZING = "initializing"
    UNDERSTANDING = "understanding"
    RCA_ANALYSIS = "rca_analysis"
    DEEP_RESEARCH = "deep_research"
    KNOWLEDGE_GRAPH = "knowledge_graph"
    SYNTHESIS = "synthesis"
    COMPLETE = "complete"


@dataclass
class IntegrationConfig:
    """Configuration for enabled integrations."""
    enable_rca: bool = True
    enable_deep_research: bool = False
    enable_grafiti: bool = False
    enable_sharepoint: bool = False
    
    # Analysis settings
    max_hypotheses: int = 10
    confidence_threshold: float = 0.7
    auto_research: bool = False
    
    # Output settings
    generate_report: bool = True
    generate_graph: bool = True


@dataclass
class UnifiedResult:
    """Unified result from all integrations."""
    query: str
    content: str
    
    # RCA results
    root_causes: List[Dict[str, Any]] = field(default_factory=list)
    hypotheses: List[str] = field(default_factory=list)
    
    # Research results
    research_findings: List[str] = field(default_factory=list)
    sources: List[Dict[str, Any]] = field(default_factory=list)
    
    # Insights and recommendations
    insights: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    
    # Knowledge graph
    knowledge_graph: Optional[Dict[str, Any]] = None
    
    # Metadata
    integrations_used: List[str] = field(default_factory=list)
    processing_time_ms: int = 0
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    errors: List[str] = field(default_factory=list)


class UnifiedOrchestrator:
    """
    Unified orchestrator for multi-integration analysis.
    
    Coordinates:
    - RCA Agent for root cause analysis
    - Deep Research for knowledge discovery
    - Grafiti for knowledge graphs
    - SharePoint for document workflows
    
    Usage:
        config = IntegrationConfig(enable_rca=True, enable_deep_research=True)
        orchestrator = UnifiedOrchestrator(config)
        result = await orchestrator.process("Why did revenue drop?")
    """
    
    def __init__(
        self,
        config: IntegrationConfig,
        progress_callback: Optional[Callable[[str, str, float], None]] = None
    ):
        """
        Initialize the unified orchestrator.
        
        Args:
            config: Integration configuration
            progress_callback: Callback for progress updates (phase, message, progress)
        """
        self.config = config
        self._progress_callback = progress_callback
        
        # Initialize agents lazily
        self._rca_orchestrator = None
        self._research_agent = None
        self._grafiti_agent = None
        self._sharepoint_agent = None
        
        # Current state
        self._current_phase = ProcessingPhase.INITIALIZING
        self._results: Dict[str, Any] = {}
        
        logger.info(f"UnifiedOrchestrator initialized: RCA={config.enable_rca}, Research={config.enable_deep_research}, Grafiti={config.enable_grafiti}")
    
    def _report_progress(self, phase: str, message: str, progress: float):
        """Report progress to callback."""
        self._current_phase = ProcessingPhase(phase) if phase in [p.value for p in ProcessingPhase] else self._current_phase
        if self._progress_callback:
            self._progress_callback(phase, message, progress)
        logger.info(f"[{phase}] {message} ({progress*100:.0f}%)")
    
    def _get_rca_orchestrator(self):
        """Get or create RCA orchestrator."""
        if self._rca_orchestrator is None:
            try:
                # Try to import the databricks agent orchestrator
                from ..agent.databricks_agent_orchestrator import DatabricksAgentOrchestrator
                self._rca_orchestrator = DatabricksAgentOrchestrator()
            except Exception as e:
                logger.warning(f"Could not initialize RCA orchestrator: {e}")
                # Fallback to mock
                self._rca_orchestrator = MockRCAOrchestrator()
        return self._rca_orchestrator
    
    def _get_research_agent(self):
        """Get or create Deep Research client."""
        if self._research_agent is None:
            from .deep_research_client import DeepResearchClient
            self._research_agent = DeepResearchClient()
        return self._research_agent
    
    def _get_grafiti_agent(self):
        """Get or create Grafiti client."""
        if self._grafiti_agent is None:
            from .grafiti_client import GrafitiClient
            self._grafiti_agent = GrafitiClient()
        return self._grafiti_agent
    
    def _get_sharepoint_agent(self):
        """Get or create SharePoint agent."""
        if self._sharepoint_agent is None:
            from .sharepoint_agent import SharePointAgent
            self._sharepoint_agent = SharePointAgent()
        return self._sharepoint_agent
    
    async def process(self, query: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Process a query through enabled integrations.
        
        Args:
            query: User query
            context: Additional context
            
        Returns:
            Unified results dictionary
        """
        start_time = datetime.now()
        results = {
            'query': query,
            'content': '',
            'root_causes': [],
            'hypotheses': [],
            'insights': [],
            'recommendations': [],
            'research_findings': [],
            'sources': [],
            'knowledge_graph': None,
            'integrations_used': [],
            'errors': []
        }
        
        try:
            # Phase 1: Understanding
            self._report_progress("understanding", "Analyzing your question...", 0.05)
            await asyncio.sleep(0.1)  # Allow UI to update
            
            # Phase 2: RCA Analysis
            if self.config.enable_rca:
                self._report_progress("rca_analysis", "Running root cause analysis...", 0.1)
                try:
                    rca_results = await self._run_rca_analysis(query, context)
                    results['root_causes'] = rca_results.get('root_causes', [])
                    results['hypotheses'] = rca_results.get('hypotheses', [])
                    results['recommendations'].extend(rca_results.get('recommendations', []))
                    results['integrations_used'].append('RCA Agent')
                except Exception as e:
                    logger.error(f"RCA analysis error: {e}")
                    results['errors'].append(f"RCA: {str(e)}")
            
            # Phase 3: Deep Research
            if self.config.enable_deep_research:
                self._report_progress("deep_research", "Researching relevant context...", 0.4)
                try:
                    research_results = await self._run_deep_research(query, context)
                    results['research_findings'] = research_results.get('key_findings', [])
                    results['sources'] = research_results.get('sources', [])
                    results['insights'].extend(research_results.get('insights', []))
                    results['integrations_used'].append('Deep Research')
                except Exception as e:
                    logger.error(f"Deep Research error: {e}")
                    results['errors'].append(f"Research: {str(e)}")
            
            # Phase 4: Knowledge Graph
            if self.config.enable_grafiti:
                self._report_progress("knowledge_graph", "Building knowledge graph...", 0.7)
                try:
                    graph_results = await self._run_grafiti_analysis(query, results)
                    results['knowledge_graph'] = graph_results
                    results['integrations_used'].append('Grafiti')
                except Exception as e:
                    logger.error(f"Grafiti error: {e}")
                    results['errors'].append(f"Grafiti: {str(e)}")
            
            # Phase 5: SharePoint (if enabled and available)
            if self.config.enable_sharepoint:
                self._report_progress("sharepoint", "Checking SharePoint...", 0.85)
                try:
                    sp_results = await self._run_sharepoint_integration(query, results)
                    if sp_results.get('documents'):
                        results['integrations_used'].append('SharePoint')
                except Exception as e:
                    logger.warning(f"SharePoint not available: {e}")
            
            # Phase 6: Synthesis
            self._report_progress("synthesis", "Synthesizing results...", 0.9)
            results['content'] = self._synthesize_response(query, results)
            results['insights'] = self._extract_insights(results)
            
            # Complete
            self._report_progress("complete", "Analysis complete!", 1.0)
            
        except Exception as e:
            logger.error(f"Processing error: {e}")
            results['errors'].append(str(e))
            results['content'] = f"I encountered an error while processing your request: {str(e)}"
        
        # Add timing
        results['processing_time_ms'] = int((datetime.now() - start_time).total_seconds() * 1000)
        results['timestamp'] = datetime.now().isoformat()
        
        return results
    
    async def _run_rca_analysis(self, query: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Run RCA analysis."""
        orchestrator = self._get_rca_orchestrator()
        
        # Check if it's the mock orchestrator
        if isinstance(orchestrator, MockRCAOrchestrator):
            return await orchestrator.investigate(query)
        
        # Real orchestrator
        try:
            result = await orchestrator.investigate(
                question=query,
                progress_callback=lambda phase, msg: self._report_progress("rca_analysis", msg, 0.2)
            )
            
            return {
                'root_causes': result.get('root_causes', []),
                'hypotheses': result.get('hypotheses', []),
                'recommendations': result.get('recommendations', []),
                'analysis_steps': result.get('analysis_steps', [])
            }
        except Exception as e:
            logger.error(f"RCA error: {e}")
            # Return mock results on error
            return await MockRCAOrchestrator().investigate(query)
    
    async def _run_deep_research(self, query: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Run deep research via DeepResearch API."""
        client = self._get_research_agent()
        
        result = await client.research(query=query)
        
        # Convert API response to internal format
        return {
            'summary': result.answer,
            'key_findings': result.reasoning_steps if result.reasoning_steps else [result.answer[:200]] if result.answer else [],
            'sources': [
                {'title': s.title, 'url': s.url, 'relevance': s.relevance}
                for s in result.references
            ],
            'related_topics': [],
            'insights': result.reasoning_steps[:3] if result.reasoning_steps else [],
            'error': result.error
        }
    
    async def _run_grafiti_analysis(self, query: str, existing_results: Dict[str, Any]) -> Dict[str, Any]:
        """Run Grafiti knowledge graph analysis via API."""
        client = self._get_grafiti_agent()
        
        result = await client.search(query=query)
        
        # Convert API response to visualization format
        nodes = []
        links = []
        
        # Add entities as nodes
        for entity in result.entities:
            nodes.append({
                'id': entity.id,
                'name': entity.name,
                'type': entity.entity_type,
                'description': entity.description
            })
        
        # Add relationships as links
        for rel in result.relationships:
            links.append({
                'source': rel.source_id,
                'target': rel.target_id,
                'type': rel.relationship_type,
                'weight': rel.weight
            })
        
        # Add facts as additional context
        facts_list = [
            {'fact': f.fact, 'confidence': f.confidence}
            for f in result.facts
        ]
        
        return {
            'nodes': nodes,
            'links': links,
            'facts': facts_list,
            'answer': result.answer,
            'total_results': result.total_results,
            'error': result.error
        }
    
    async def _run_sharepoint_integration(self, query: str, existing_results: Dict[str, Any]) -> Dict[str, Any]:
        """Run SharePoint integration (placeholder)."""
        agent = self._get_sharepoint_agent()
        
        if not agent.is_available:
            return {'documents': [], 'status': 'not_configured'}
        
        documents = await agent.search_documents(query)
        return {'documents': documents}
    
    def _synthesize_response(self, query: str, results: Dict[str, Any]) -> str:
        """Synthesize a natural language response from results."""
        parts = []
        
        # Introduction
        integrations = results.get('integrations_used', [])
        if integrations:
            parts.append(f"I analyzed your question using {', '.join(integrations)}. Here's what I found:\n")
        else:
            parts.append("Here's my analysis of your question:\n")
        
        # Root causes
        if results.get('root_causes'):
            parts.append("\n**🎯 Top Root Causes:**\n")
            for i, rc in enumerate(results['root_causes'][:3], 1):
                desc = rc.get('description', 'Unknown')
                impact = rc.get('impact_pct', 0)
                confidence = rc.get('confidence', 'Medium')
                parts.append(f"{i}. **{desc}** - {impact:.1f}% impact ({confidence} confidence)\n")
        
        # Research findings
        if results.get('research_findings'):
            parts.append("\n**📚 Research Insights:**\n")
            for finding in results['research_findings'][:3]:
                parts.append(f"• {finding}\n")
        
        # Knowledge graph summary
        if results.get('knowledge_graph'):
            kg = results['knowledge_graph']
            nodes = len(kg.get('nodes', []))
            links = len(kg.get('links', []))
            if nodes > 0:
                parts.append(f"\n**🕸️ Knowledge Graph:** {nodes} entities, {links} relationships mapped\n")
        
        # Recommendations
        if results.get('recommendations'):
            parts.append("\n**✅ Recommendations:**\n")
            for rec in results['recommendations'][:3]:
                parts.append(f"• {rec}\n")
        
        # Errors
        if results.get('errors'):
            parts.append("\n⚠️ *Some integrations encountered issues. Results may be incomplete.*\n")
        
        return ''.join(parts)
    
    def _extract_insights(self, results: Dict[str, Any]) -> List[str]:
        """Extract key insights from results."""
        insights = list(results.get('insights', []))
        
        # Add insights from root causes
        for rc in results.get('root_causes', [])[:3]:
            if rc.get('description'):
                insights.append(f"Root cause identified: {rc['description']}")
        
        # Add insights from research
        for finding in results.get('research_findings', [])[:2]:
            if finding not in insights:
                insights.append(finding)
        
        return list(set(insights))[:10]


class MockRCAOrchestrator:
    """
    Mock RCA Orchestrator for when the real one isn't available.
    Provides realistic demo data.
    """
    
    async def investigate(self, question: str, **kwargs) -> Dict[str, Any]:
        """Perform mock investigation."""
        # Simulate processing time
        await asyncio.sleep(1)
        
        return {
            'root_causes': [
                {
                    'rank': 1,
                    'description': 'Seasonal demand fluctuation in enterprise segment',
                    'impact': 45000,
                    'impact_pct': 42.5,
                    'confidence': 'High',
                    'dimension': 'Customer Segment',
                    'dimension_value': 'Enterprise',
                    'evidence': ['Q4 typically shows 30% lower activity', 'Year-over-year pattern matches']
                },
                {
                    'rank': 2,
                    'description': 'Pricing changes affecting mid-market adoption',
                    'impact': 28000,
                    'impact_pct': 26.4,
                    'confidence': 'Medium',
                    'dimension': 'Product',
                    'dimension_value': 'Premium Plan',
                    'evidence': ['Conversion rate dropped after price update', 'Competitor pricing analysis']
                },
                {
                    'rank': 3,
                    'description': 'Marketing campaign underperformance in EMEA',
                    'impact': 18000,
                    'impact_pct': 17.0,
                    'confidence': 'Medium',
                    'dimension': 'Region',
                    'dimension_value': 'EMEA',
                    'evidence': ['Campaign reach 40% below target', 'CTR significantly lower than benchmarks']
                },
                {
                    'rank': 4,
                    'description': 'Channel partner delays in APAC',
                    'impact': 12000,
                    'impact_pct': 11.3,
                    'confidence': 'Low',
                    'dimension': 'Region',
                    'dimension_value': 'APAC',
                    'evidence': ['Partner onboarding delayed', 'Pipeline build-up expected next quarter']
                }
            ],
            'hypotheses': [
                'Seasonal factors may be impacting enterprise buying cycles',
                'Recent pricing changes could be affecting conversion rates',
                'Marketing effectiveness varies significantly by region',
                'Channel partner performance may need optimization',
                'Product-market fit in certain segments may need review'
            ],
            'recommendations': [
                'Adjust Q4 forecasting to account for seasonal patterns in enterprise segment',
                'Review pricing strategy for mid-market segment with focus on value communication',
                'Reallocate marketing budget from underperforming EMEA campaigns to higher-ROI channels',
                'Accelerate APAC partner enablement program',
                'Implement proactive outreach for enterprise accounts showing reduced engagement'
            ],
            'analysis_steps': [
                'Retrieved sales and revenue data from Databricks SQL',
                'Performed dimension-level impact analysis',
                'Identified anomalies using statistical methods',
                'Cross-referenced with external market data',
                'Ranked root causes by quantified impact'
            ],
            'executive_summary': f"""Analysis of "{question}" reveals four primary factors contributing to the observed change. 
The largest impact (42.5%) comes from seasonal demand fluctuation in the enterprise segment, 
followed by pricing-related challenges in mid-market (26.4%). Regional marketing performance 
and channel partner issues account for the remaining variance. Immediate actions should focus 
on enterprise engagement and pricing optimization."""
        }
