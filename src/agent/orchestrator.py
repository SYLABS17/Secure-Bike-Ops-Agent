"""
Multi-Agent Orchestrator
Coordinates multiple specialized agents for RCA investigations
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional, Callable
from pathlib import Path
import yaml

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (
    FunctionToolDefinition,
    FunctionDefinition
)
from azure.identity import DefaultAzureCredential

from .multi_agent_framework import (
    AgentRole, AgentMessage, MessageType, TaskStatus, TaskPriority,
    TaskResult, InvestigationContext, BaseAgent,
    DataRetrievalAgent, HypothesisAgent, RCAAnalystAgent,
    ReportGeneratorAgent, ValidatorAgent, InsightSynthesizerAgent
)
from .observability import (
    ObservabilityManager, create_span, record_metric,
    InvestigationTracer, MetricsCollector
)

logger = logging.getLogger(__name__)


class MultiAgentOrchestrator:
    """
    Orchestrates multiple specialized agents for RCA investigations.
    
    Workflow:
    1. User submits question
    2. Orchestrator creates investigation context
    3. Data Retrieval Agent fetches relevant data
    4. Hypothesis Agent generates testable hypotheses
    5. RCA Analyst Agent tests each hypothesis
    6. Validator Agent validates findings
    7. Insight Synthesizer connects dots
    8. Report Generator creates executive summary
    """
    
    def __init__(
        self,
        project_connection_string: str,
        prompts_path: Optional[str] = None,
        enable_observability: bool = True
    ):
        """
        Initialize the multi-agent orchestrator.
        
        Args:
            project_connection_string: Azure AI Foundry connection string
            prompts_path: Path to prompts YAML file
            enable_observability: Enable logging, tracing, metrics
        """
        self.project_connection_string = project_connection_string
        
        # Initialize Azure AI client
        self.client = AIProjectClient.from_connection_string(
            conn_str=project_connection_string,
            credential=DefaultAzureCredential()
        )
        
        # Load prompts
        self.prompts = self._load_prompts(prompts_path)
        
        # Initialize observability
        self.observability = ObservabilityManager(enabled=enable_observability)
        self.tracer = InvestigationTracer(self.observability)
        self.metrics = MetricsCollector(self.observability)
        
        # Agent registry
        self.agents: Dict[AgentRole, BaseAgent] = {}
        
        # Tool handlers
        self.tool_handlers: Dict[str, Callable] = {}
        
        # Investigation state
        self.active_investigations: Dict[str, InvestigationContext] = {}
        
        logger.info("Multi-Agent Orchestrator initialized")
    
    def _load_prompts(self, prompts_path: Optional[str] = None) -> Dict[str, Any]:
        """Load prompts from YAML file."""
        if prompts_path is None:
            prompts_path = Path(__file__).parent.parent.parent / "config" / "multi_agent_prompts.yaml"
        
        prompts_path = Path(prompts_path)
        
        if prompts_path.exists():
            with open(prompts_path, 'r') as f:
                return yaml.safe_load(f)
        
        logger.warning(f"Prompts file not found: {prompts_path}")
        return {}
    
    def register_tool_handler(self, tool_name: str, handler: Callable):
        """Register a tool handler function."""
        self.tool_handlers[tool_name] = handler
        logger.info(f"Registered tool handler: {tool_name}")
    
    def _create_agents(self):
        """Create all specialized agents."""
        logger.info("Creating specialized agents...")
        
        # Data Retrieval Agent
        self.agents[AgentRole.DATA_RETRIEVAL] = DataRetrievalAgent(
            client=self.client,
            system_prompt=self.prompts.get('data_retrieval', {}).get('system_prompt', '')
        )
        
        # Hypothesis Generator Agent
        self.agents[AgentRole.HYPOTHESIS_GENERATOR] = HypothesisAgent(
            client=self.client,
            system_prompt=self.prompts.get('hypothesis_generator', {}).get('system_prompt', '')
        )
        
        # RCA Analyst Agent with tools
        analyst_tools = self._create_analyst_tools()
        self.agents[AgentRole.RCA_ANALYST] = RCAAnalystAgent(
            client=self.client,
            system_prompt=self.prompts.get('rca_analyst', {}).get('system_prompt', ''),
            tools=analyst_tools
        )
        
        # Register tool handlers for analyst
        for tool_name, handler in self.tool_handlers.items():
            self.agents[AgentRole.RCA_ANALYST].register_tool_handler(tool_name, handler)
        
        # Report Generator Agent
        self.agents[AgentRole.REPORT_GENERATOR] = ReportGeneratorAgent(
            client=self.client,
            system_prompt=self.prompts.get('report_generator', {}).get('system_prompt', '')
        )
        
        # Validator Agent
        self.agents[AgentRole.VALIDATOR] = ValidatorAgent(
            client=self.client,
            system_prompt=self.prompts.get('validator', {}).get('system_prompt', '')
        )
        
        # Insight Synthesizer Agent
        self.agents[AgentRole.INSIGHT_SYNTHESIZER] = InsightSynthesizerAgent(
            client=self.client,
            system_prompt=self.prompts.get('insight_synthesizer', {}).get('system_prompt', '')
        )
        
        logger.info(f"Created {len(self.agents)} specialized agents")
    
    def _create_analyst_tools(self) -> List[FunctionToolDefinition]:
        """Create tool definitions for the RCA Analyst agent."""
        return [
            FunctionToolDefinition(
                function=FunctionDefinition(
                    name="execute_sql_query",
                    description="Execute SQL query against Databricks SQL warehouse",
                    parameters={
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "SQL query to execute"
                            },
                            "max_rows": {
                                "type": "integer",
                                "description": "Maximum rows to return",
                                "default": 1000
                            }
                        },
                        "required": ["query"]
                    }
                )
            ),
            FunctionToolDefinition(
                function=FunctionDefinition(
                    name="analyze_pareto",
                    description="Perform Pareto analysis to find vital few contributors",
                    parameters={
                        "type": "object",
                        "properties": {
                            "data_json": {
                                "type": "string",
                                "description": "JSON string of data from SQL query"
                            },
                            "dimension_column": {
                                "type": "string",
                                "description": "Column to group by"
                            },
                            "value_column": {
                                "type": "string",
                                "description": "Column with values to analyze"
                            },
                            "threshold": {
                                "type": "number",
                                "description": "Cumulative threshold (default 0.8)",
                                "default": 0.8
                            }
                        },
                        "required": ["data_json", "dimension_column", "value_column"]
                    }
                )
            ),
            FunctionToolDefinition(
                function=FunctionDefinition(
                    name="analyze_contribution",
                    description="Analyze contribution of each dimension to total change",
                    parameters={
                        "type": "object",
                        "properties": {
                            "data_json": {
                                "type": "string",
                                "description": "JSON string of data"
                            },
                            "dimension_column": {
                                "type": "string",
                                "description": "Column with dimension values"
                            },
                            "baseline_column": {
                                "type": "string",
                                "description": "Column with baseline values"
                            },
                            "comparison_column": {
                                "type": "string",
                                "description": "Column with comparison values"
                            }
                        },
                        "required": ["data_json", "dimension_column", "baseline_column", "comparison_column"]
                    }
                )
            ),
            FunctionToolDefinition(
                function=FunctionDefinition(
                    name="detect_anomalies",
                    description="Detect statistical anomalies in data",
                    parameters={
                        "type": "object",
                        "properties": {
                            "data_json": {
                                "type": "string",
                                "description": "JSON string of data"
                            },
                            "dimension_column": {
                                "type": "string",
                                "description": "Column with dimension values"
                            },
                            "value_column": {
                                "type": "string",
                                "description": "Column with values to check"
                            },
                            "method": {
                                "type": "string",
                                "description": "Detection method: zscore, iqr, or modified_zscore",
                                "default": "zscore"
                            },
                            "threshold": {
                                "type": "number",
                                "description": "Detection threshold",
                                "default": 2.0
                            }
                        },
                        "required": ["data_json", "dimension_column", "value_column"]
                    }
                )
            )
        ]
    
    async def investigate(
        self,
        question: str,
        metric: Optional[str] = None,
        baseline_period: Optional[str] = None,
        comparison_period: Optional[str] = None,
        verbose: bool = False
    ) -> Dict[str, Any]:
        """
        Run a full RCA investigation.
        
        Args:
            question: Natural language business question
            metric: Primary metric to analyze
            baseline_period: Baseline time period
            comparison_period: Comparison time period
            verbose: Print progress updates
            
        Returns:
            Investigation results including root causes and recommendations
        """
        # Create investigation context
        context = InvestigationContext(
            question=question,
            metric=metric,
            baseline_period=baseline_period,
            comparison_period=comparison_period
        )
        
        self.active_investigations[context.investigation_id] = context
        
        # Start tracing
        with self.tracer.trace_investigation(context.investigation_id, question):
            
            # Create agents if not already done
            if not self.agents:
                self._create_agents()
            
            if verbose:
                print(f"\n{'='*60}")
                print(f"Starting RCA Investigation: {context.investigation_id[:8]}...")
                print(f"Question: {question}")
                print(f"{'='*60}\n")
            
            try:
                # Phase 1: Data Retrieval
                if verbose:
                    print("📊 Phase 1: Retrieving data...")
                
                with self.tracer.trace_phase("data_retrieval"):
                    data_result = await self._run_agent(
                        AgentRole.DATA_RETRIEVAL,
                        AgentMessage(
                            message_type=MessageType.TASK_REQUEST,
                            sender=AgentRole.ORCHESTRATOR,
                            recipient=AgentRole.DATA_RETRIEVAL,
                            content={
                                "request": f"Retrieve data to investigate: {question}",
                                "dimensions": ["territory", "product", "time"]
                            },
                            priority=TaskPriority.HIGH
                        ),
                        context
                    )
                    
                    self.metrics.record_agent_task(
                        AgentRole.DATA_RETRIEVAL, 
                        data_result.status, 
                        data_result.duration_ms
                    )
                
                if verbose:
                    print(f"   ✓ Data retrieval complete ({data_result.duration_ms}ms)")
                
                # Phase 2: Hypothesis Generation
                if verbose:
                    print("💡 Phase 2: Generating hypotheses...")
                
                with self.tracer.trace_phase("hypothesis_generation"):
                    hypothesis_result = await self._run_agent(
                        AgentRole.HYPOTHESIS_GENERATOR,
                        AgentMessage(
                            message_type=MessageType.TASK_REQUEST,
                            sender=AgentRole.ORCHESTRATOR,
                            recipient=AgentRole.HYPOTHESIS_GENERATOR,
                            content={
                                "context": f"Question: {question}, Data retrieved: {len(context.raw_data)} datasets"
                            },
                            priority=TaskPriority.HIGH
                        ),
                        context
                    )
                    
                    self.metrics.record_agent_task(
                        AgentRole.HYPOTHESIS_GENERATOR,
                        hypothesis_result.status,
                        hypothesis_result.duration_ms
                    )
                
                if verbose:
                    print(f"   ✓ Hypotheses generated ({hypothesis_result.duration_ms}ms)")
                
                # Phase 3: Statistical Analysis
                if verbose:
                    print("📈 Phase 3: Running statistical analysis...")
                
                with self.tracer.trace_phase("statistical_analysis"):
                    analysis_result = await self._run_agent(
                        AgentRole.RCA_ANALYST,
                        AgentMessage(
                            message_type=MessageType.TASK_REQUEST,
                            sender=AgentRole.ORCHESTRATOR,
                            recipient=AgentRole.RCA_ANALYST,
                            content={
                                "analysis_type": "comprehensive",
                                "request": "Test hypotheses and quantify root causes"
                            },
                            priority=TaskPriority.HIGH
                        ),
                        context
                    )
                    
                    self.metrics.record_agent_task(
                        AgentRole.RCA_ANALYST,
                        analysis_result.status,
                        analysis_result.duration_ms
                    )
                
                if verbose:
                    print(f"   ✓ Analysis complete ({analysis_result.duration_ms}ms)")
                
                # Phase 4: Validation
                if verbose:
                    print("✅ Phase 4: Validating findings...")
                
                with self.tracer.trace_phase("validation"):
                    validation_result = await self._run_agent(
                        AgentRole.VALIDATOR,
                        AgentMessage(
                            message_type=MessageType.TASK_REQUEST,
                            sender=AgentRole.ORCHESTRATOR,
                            recipient=AgentRole.VALIDATOR,
                            content={
                                "findings": json.dumps([r.get('response', '') for r in context.analysis_results])
                            },
                            priority=TaskPriority.MEDIUM
                        ),
                        context
                    )
                    
                    self.metrics.record_agent_task(
                        AgentRole.VALIDATOR,
                        validation_result.status,
                        validation_result.duration_ms
                    )
                
                if verbose:
                    print(f"   ✓ Validation complete ({validation_result.duration_ms}ms)")
                
                # Phase 5: Insight Synthesis
                if verbose:
                    print("🔮 Phase 5: Synthesizing insights...")
                
                with self.tracer.trace_phase("insight_synthesis"):
                    insights_result = await self._run_agent(
                        AgentRole.INSIGHT_SYNTHESIZER,
                        AgentMessage(
                            message_type=MessageType.TASK_REQUEST,
                            sender=AgentRole.ORCHESTRATOR,
                            recipient=AgentRole.INSIGHT_SYNTHESIZER,
                            content={},
                            priority=TaskPriority.MEDIUM
                        ),
                        context
                    )
                    
                    self.metrics.record_agent_task(
                        AgentRole.INSIGHT_SYNTHESIZER,
                        insights_result.status,
                        insights_result.duration_ms
                    )
                
                if verbose:
                    print(f"   ✓ Insights synthesized ({insights_result.duration_ms}ms)")
                
                # Phase 6: Report Generation
                if verbose:
                    print("📝 Phase 6: Generating report...")
                
                with self.tracer.trace_phase("report_generation"):
                    report_result = await self._run_agent(
                        AgentRole.REPORT_GENERATOR,
                        AgentMessage(
                            message_type=MessageType.TASK_REQUEST,
                            sender=AgentRole.ORCHESTRATOR,
                            recipient=AgentRole.REPORT_GENERATOR,
                            content={},
                            priority=TaskPriority.HIGH
                        ),
                        context
                    )
                    
                    self.metrics.record_agent_task(
                        AgentRole.REPORT_GENERATOR,
                        report_result.status,
                        report_result.duration_ms
                    )
                
                if verbose:
                    print(f"   ✓ Report generated ({report_result.duration_ms}ms)")
                
                # Mark investigation complete
                context.status = TaskStatus.COMPLETED
                context.completed_at = datetime.utcnow().isoformat()
                
                # Compile final result
                final_result = {
                    "investigation_id": context.investigation_id,
                    "question": question,
                    "status": "completed",
                    "report": report_result.result.get("report", "") if report_result.result else "",
                    "insights": insights_result.result.get("insights", "") if insights_result.result else "",
                    "validation": validation_result.result.get("response", "") if validation_result.result else "",
                    "metadata": {
                        "started_at": context.started_at,
                        "completed_at": context.completed_at,
                        "hypotheses_generated": len(context.hypotheses),
                        "analyses_performed": len(context.analysis_results),
                        "total_duration_ms": sum([
                            data_result.duration_ms,
                            hypothesis_result.duration_ms,
                            analysis_result.duration_ms,
                            validation_result.duration_ms,
                            insights_result.duration_ms,
                            report_result.duration_ms
                        ])
                    }
                }
                
                if verbose:
                    print(f"\n{'='*60}")
                    print("✅ Investigation Complete!")
                    print(f"Total time: {final_result['metadata']['total_duration_ms']}ms")
                    print(f"{'='*60}\n")
                
                # Record completion metric
                self.metrics.record_investigation_complete(
                    context.investigation_id,
                    final_result['metadata']['total_duration_ms']
                )
                
                return final_result
                
            except Exception as e:
                logger.error(f"Investigation failed: {e}", exc_info=True)
                context.status = TaskStatus.FAILED
                context.completed_at = datetime.utcnow().isoformat()
                
                self.metrics.record_investigation_error(context.investigation_id, str(e))
                
                return {
                    "investigation_id": context.investigation_id,
                    "question": question,
                    "status": "failed",
                    "error": str(e),
                    "metadata": {
                        "started_at": context.started_at,
                        "completed_at": context.completed_at
                    }
                }
    
    async def _run_agent(
        self,
        role: AgentRole,
        message: AgentMessage,
        context: InvestigationContext
    ) -> TaskResult:
        """Run a specific agent with the given message."""
        agent = self.agents.get(role)
        
        if not agent:
            return TaskResult(
                task_id=message.id,
                agent_role=role,
                status=TaskStatus.FAILED,
                error=f"Agent not found: {role.value}"
            )
        
        return await agent.process_message(message, context)
    
    def get_investigation_status(self, investigation_id: str) -> Optional[Dict[str, Any]]:
        """Get status of an investigation."""
        context = self.active_investigations.get(investigation_id)
        if context:
            return context.to_dict()
        return None
    
    def get_metrics_summary(self) -> Dict[str, Any]:
        """Get metrics summary from the orchestrator."""
        return self.metrics.get_summary()
    
    def cleanup(self):
        """Clean up all agents and resources."""
        logger.info("Cleaning up orchestrator...")
        
        for role, agent in self.agents.items():
            try:
                agent.cleanup()
            except Exception as e:
                logger.warning(f"Failed to cleanup agent {role.value}: {e}")
        
        self.agents.clear()
        self.active_investigations.clear()
        
        logger.info("Orchestrator cleanup complete")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()
        return False


# ==============================================================================
# CONVENIENCE FUNCTIONS
# ==============================================================================

async def run_investigation(
    project_connection_string: str,
    question: str,
    tool_handlers: Optional[Dict[str, Callable]] = None,
    verbose: bool = True
) -> Dict[str, Any]:
    """
    Convenience function to run an RCA investigation.
    
    Args:
        project_connection_string: Azure AI Foundry connection string
        question: Business question to investigate
        tool_handlers: Optional dict of tool name -> handler function
        verbose: Print progress
        
    Returns:
        Investigation results
    """
    orchestrator = MultiAgentOrchestrator(project_connection_string)
    
    # Register tool handlers
    if tool_handlers:
        for name, handler in tool_handlers.items():
            orchestrator.register_tool_handler(name, handler)
    
    try:
        result = await orchestrator.investigate(question, verbose=verbose)
        return result
    finally:
        orchestrator.cleanup()
