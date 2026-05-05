"""
Manual Agent Orchestrator
=========================

Orchestrates manually created agents in Azure AI Foundry.
This connects to existing agents by their IDs and coordinates them.
"""

import os
import json
import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum
import time

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (
    MessageRole, RunStatus, ToolOutput,
    RequiredFunctionToolCall
)
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)


class Phase(Enum):
    """Investigation phases."""
    INITIALIZATION = "initialization"
    DATA_RETRIEVAL = "data_retrieval"
    HYPOTHESIS_GENERATION = "hypothesis_generation"
    ANALYSIS = "analysis"
    VALIDATION = "validation"
    SYNTHESIS = "synthesis"
    REPORTING = "reporting"
    COMPLETE = "complete"


@dataclass
class InvestigationState:
    """State of an investigation."""
    investigation_id: str
    question: str
    current_phase: Phase = Phase.INITIALIZATION
    
    # Accumulated data
    raw_data: Dict[str, Any] = field(default_factory=dict)
    hypotheses: List[Dict] = field(default_factory=list)
    analysis_results: List[Dict] = field(default_factory=list)
    validation_results: Dict[str, Any] = field(default_factory=dict)
    insights: str = ""
    final_report: str = ""
    
    # Metadata
    started_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    phase_timings: Dict[str, int] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        return {
            "investigation_id": self.investigation_id,
            "question": self.question,
            "current_phase": self.current_phase.value,
            "phases_completed": list(self.phase_timings.keys()),
            "hypotheses_count": len(self.hypotheses),
            "analysis_count": len(self.analysis_results),
            "has_report": bool(self.final_report),
            "errors": self.errors
        }


class ManualAgentOrchestrator:
    """
    Orchestrates manually created agents in Azure AI Foundry.
    
    This class connects to agents that were created manually in the
    AI Foundry portal and coordinates them for RCA investigations.
    """
    
    def __init__(
        self,
        project_connection_string: str = None,
        agent_ids: Dict[str, str] = None,
        tool_handlers: Dict[str, Callable] = None,
        on_phase_update: Callable[[Phase, str], None] = None,
        on_agent_response: Callable[[str, str], None] = None
    ):
        """
        Initialize the orchestrator.
        
        Args:
            project_connection_string: Azure AI Foundry connection string
            agent_ids: Dict mapping role names to HTTP paths
            tool_handlers: Dict mapping tool names to handler functions
            on_phase_update: Callback for phase updates (for UI)
            on_agent_response: Callback for agent responses (for UI)
        """
        self.connection_string = project_connection_string or os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING")
        
        # Load HTTP paths from environment if not provided
        self.agent_ids = agent_ids or {
            "orchestrator": os.getenv("AGENT_ORCHESTRATOR_ID"),
            "data_retrieval": os.getenv("AGENT_DATA_RETRIEVAL_ID"),
            "hypothesis_generator": os.getenv("AGENT_HYPOTHESIS_ID"),
            "rca_analyst": os.getenv("AGENT_RCA_ANALYST_ID"),
            "validator": os.getenv("AGENT_VALIDATOR_ID"),
            "insight_synthesizer": os.getenv("AGENT_INSIGHT_SYNTHESIZER_ID"),
            "report_generator": os.getenv("AGENT_REPORT_GENERATOR_ID"),
        }
        
        # Remove None values
        self.agent_ids = {k: v for k, v in self.agent_ids.items() if v}
        
        self.tool_handlers = tool_handlers or {}
        self.on_phase_update = on_phase_update
        self.on_agent_response = on_agent_response
        
        # Initialize client
        self.client = AIProjectClient.from_connection_string(
            conn_str=self.connection_string,
            credential=DefaultAzureCredential()
        )
        
        # Active threads for cleanup
        self._active_threads: List[str] = []
        
        logger.info(f"Orchestrator initialized with {len(self.agent_ids)} agents")
    
    def _notify_phase(self, phase: Phase, message: str):
        """Notify about phase change."""
        logger.info(f"Phase: {phase.value} - {message}")
        if self.on_phase_update:
            self.on_phase_update(phase, message)
    
    def _notify_response(self, agent: str, response: str):
        """Notify about agent response."""
        if self.on_agent_response:
            self.on_agent_response(agent, response)
    
    async def _call_agent(
        self,
        agent_role: str,
        message: str,
        state: InvestigationState,
        timeout: int = 120
    ) -> str:
        """
        Call a specific agent and get response.
        
        Args:
            agent_role: Role of the agent (e.g., 'data_retrieval')
            message: Message to send to the agent
            state: Current investigation state
            timeout: Maximum wait time in seconds
            
        Returns:
            Agent's response text
        """
        agent_id = self.agent_ids.get(agent_role)
        if not agent_id:
            raise ValueError(f"Agent not configured: {agent_role}")
        
        logger.info(f"Calling agent: {agent_role}")
        start_time = time.time()
        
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
            while run.status in [RunStatus.QUEUED, RunStatus.IN_PROGRESS, RunStatus.REQUIRES_ACTION]:
                elapsed = time.time() - start_time
                if elapsed > timeout:
                    raise TimeoutError(f"Agent {agent_role} timed out after {timeout}s")
                
                # Handle tool calls
                if run.status == RunStatus.REQUIRES_ACTION:
                    tool_outputs = await self._handle_tool_calls(run, state)
                    run = self.client.agents.submit_tool_outputs_to_run(
                        thread_id=thread.id,
                        run_id=run.id,
                        tool_outputs=tool_outputs
                    )
                else:
                    await asyncio.sleep(1)
                    run = self.client.agents.get_run(
                        thread_id=thread.id,
                        run_id=run.id
                    )
            
            # Get response
            if run.status == RunStatus.COMPLETED:
                messages = self.client.agents.list_messages(thread_id=thread.id)
                assistant_messages = [m for m in messages.data if m.role == MessageRole.ASSISTANT]
                
                if assistant_messages:
                    response = assistant_messages[0].content[0].text.value
                    
                    # Cleanup
                    self.client.agents.delete_thread(thread.id)
                    self._active_threads.remove(thread.id)
                    
                    duration = int((time.time() - start_time) * 1000)
                    logger.info(f"Agent {agent_role} completed in {duration}ms")
                    
                    self._notify_response(agent_role, response)
                    return response
            
            raise RuntimeError(f"Agent run failed with status: {run.status}")
            
        except Exception as e:
            logger.error(f"Agent {agent_role} failed: {e}")
            state.errors.append(f"{agent_role}: {str(e)}")
            raise
    
    async def _handle_tool_calls(self, run, state: InvestigationState) -> List[ToolOutput]:
        """Handle tool calls from an agent."""
        tool_outputs = []
        
        for tool_call in run.required_action.submit_tool_outputs.tool_calls:
            if isinstance(tool_call, RequiredFunctionToolCall):
                func_name = tool_call.function.name
                func_args = json.loads(tool_call.function.arguments)
                
                logger.info(f"Tool call: {func_name}")
                
                if func_name in self.tool_handlers:
                    try:
                        handler = self.tool_handlers[func_name]
                        
                        # Call handler (with state if it accepts it)
                        if asyncio.iscoroutinefunction(handler):
                            result = await handler(**func_args)
                        else:
                            result = handler(**func_args)
                        
                        if not isinstance(result, str):
                            result = json.dumps(result, default=str)
                        
                        tool_outputs.append(ToolOutput(
                            tool_call_id=tool_call.id,
                            output=result
                        ))
                        
                    except Exception as e:
                        logger.error(f"Tool {func_name} failed: {e}")
                        tool_outputs.append(ToolOutput(
                            tool_call_id=tool_call.id,
                            output=json.dumps({"error": str(e)})
                        ))
                else:
                    logger.warning(f"Unknown tool: {func_name}")
                    tool_outputs.append(ToolOutput(
                        tool_call_id=tool_call.id,
                        output=json.dumps({"error": f"Tool not found: {func_name}"})
                    ))
        
        return tool_outputs
    
    async def investigate(
        self,
        question: str,
        context: str = "",
        skip_validation: bool = False,
        skip_synthesis: bool = False
    ) -> Dict[str, Any]:
        """
        Run a full RCA investigation.
        
        Args:
            question: Business question to investigate
            context: Additional context
            skip_validation: Skip the validation phase
            skip_synthesis: Skip the insight synthesis phase
            
        Returns:
            Investigation results
        """
        import uuid
        
        state = InvestigationState(
            investigation_id=str(uuid.uuid4())[:8],
            question=question
        )
        
        logger.info(f"Starting investigation: {state.investigation_id}")
        logger.info(f"Question: {question}")
        
        try:
            # ================================================================
            # PHASE 1: DATA RETRIEVAL
            # ================================================================
            self._notify_phase(Phase.DATA_RETRIEVAL, "Retrieving relevant data...")
            state.current_phase = Phase.DATA_RETRIEVAL
            phase_start = time.time()
            
            data_prompt = f"""
            Investigation Question: {question}
            
            Additional Context: {context or 'None'}
            
            Please retrieve the relevant data needed to investigate this question.
            Include:
            1. Overall metrics for the relevant time periods
            2. Breakdown by key dimensions (territory, product, customer)
            3. Period-over-period comparisons where relevant
            
            Return the data in a structured format.
            """
            
            if "data_retrieval" in self.agent_ids:
                data_response = await self._call_agent("data_retrieval", data_prompt, state)
                state.raw_data["primary"] = data_response
            else:
                logger.warning("Data retrieval agent not configured, skipping")
                state.raw_data["primary"] = "Data retrieval skipped - agent not configured"
            
            state.phase_timings["data_retrieval"] = int((time.time() - phase_start) * 1000)
            
            # ================================================================
            # PHASE 2: HYPOTHESIS GENERATION
            # ================================================================
            self._notify_phase(Phase.HYPOTHESIS_GENERATION, "Generating hypotheses...")
            state.current_phase = Phase.HYPOTHESIS_GENERATION
            phase_start = time.time()
            
            hypothesis_prompt = f"""
            Investigation Question: {question}
            
            Available Data Summary:
            {str(state.raw_data.get('primary', ''))[:2000]}
            
            Please generate 5-10 testable hypotheses that could explain the business situation.
            For each hypothesis, include:
            - Clear statement
            - Category (mix, volume, rate, temporal, operational, external)
            - How to test it
            - Prior probability (high/medium/low)
            """
            
            if "hypothesis_generator" in self.agent_ids:
                hypothesis_response = await self._call_agent("hypothesis_generator", hypothesis_prompt, state)
                state.hypotheses.append({"response": hypothesis_response})
            else:
                logger.warning("Hypothesis generator not configured, skipping")
            
            state.phase_timings["hypothesis_generation"] = int((time.time() - phase_start) * 1000)
            
            # ================================================================
            # PHASE 3: STATISTICAL ANALYSIS
            # ================================================================
            self._notify_phase(Phase.ANALYSIS, "Running statistical analysis...")
            state.current_phase = Phase.ANALYSIS
            phase_start = time.time()
            
            analysis_prompt = f"""
            Investigation Question: {question}
            
            Hypotheses to Test:
            {json.dumps([h.get('response', '')[:500] for h in state.hypotheses], indent=2)}
            
            Available Data:
            {str(state.raw_data.get('primary', ''))[:2000]}
            
            Please perform the following analyses:
            1. Pareto analysis - identify vital few contributors
            2. Contribution analysis - decompose changes by dimension
            3. Anomaly detection - find statistical outliers
            
            Quantify all findings with specific numbers.
            """
            
            if "rca_analyst" in self.agent_ids:
                analysis_response = await self._call_agent("rca_analyst", analysis_prompt, state)
                state.analysis_results.append({"response": analysis_response})
            else:
                logger.warning("RCA analyst not configured, skipping")
            
            state.phase_timings["analysis"] = int((time.time() - phase_start) * 1000)
            
            # ================================================================
            # PHASE 4: VALIDATION (Optional)
            # ================================================================
            if not skip_validation and "validator" in self.agent_ids:
                self._notify_phase(Phase.VALIDATION, "Validating findings...")
                state.current_phase = Phase.VALIDATION
                phase_start = time.time()
                
                validation_prompt = f"""
                Please validate the following analysis findings:
                
                Question: {question}
                
                Analysis Results:
                {json.dumps([a.get('response', '')[:1000] for a in state.analysis_results], indent=2)}
                
                Check for:
                1. Data quality issues
                2. Logical fallacies
                3. Statistical validity
                4. Completeness
                """
                
                validation_response = await self._call_agent("validator", validation_prompt, state)
                state.validation_results = {"response": validation_response}
                state.phase_timings["validation"] = int((time.time() - phase_start) * 1000)
            
            # ================================================================
            # PHASE 5: INSIGHT SYNTHESIS (Optional)
            # ================================================================
            if not skip_synthesis and "insight_synthesizer" in self.agent_ids:
                self._notify_phase(Phase.SYNTHESIS, "Synthesizing insights...")
                state.current_phase = Phase.SYNTHESIS
                phase_start = time.time()
                
                synthesis_prompt = f"""
                Please synthesize higher-order insights from these findings:
                
                Question: {question}
                
                Analysis Results:
                {json.dumps([a.get('response', '')[:1000] for a in state.analysis_results], indent=2)}
                
                Connect the dots and identify:
                1. Patterns across analyses
                2. Underlying themes
                3. Strategic implications
                4. Key questions for stakeholders
                """
                
                insights_response = await self._call_agent("insight_synthesizer", synthesis_prompt, state)
                state.insights = insights_response
                state.phase_timings["synthesis"] = int((time.time() - phase_start) * 1000)
            
            # ================================================================
            # PHASE 6: REPORT GENERATION
            # ================================================================
            self._notify_phase(Phase.REPORTING, "Generating report...")
            state.current_phase = Phase.REPORTING
            phase_start = time.time()
            
            report_prompt = f"""
            Please generate an executive report for this investigation:
            
            Question: {question}
            
            Key Findings:
            {json.dumps([a.get('response', '')[:1500] for a in state.analysis_results], indent=2)}
            
            Insights:
            {state.insights[:1000] if state.insights else 'N/A'}
            
            Create a report with:
            1. Executive Summary (2-3 sentences)
            2. Root Causes (ranked by impact, with percentages)
            3. Supporting Evidence
            4. Recommendations (immediate, short-term, investigate)
            5. Confidence Assessment
            """
            
            if "report_generator" in self.agent_ids:
                report_response = await self._call_agent("report_generator", report_prompt, state)
                state.final_report = report_response
            else:
                # Fallback - use analysis results as report
                state.final_report = f"""
                # Investigation Report
                
                ## Question
                {question}
                
                ## Findings
                {state.analysis_results[0].get('response', 'No analysis performed') if state.analysis_results else 'No analysis performed'}
                """
            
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
                "hypotheses_count": len(state.hypotheses),
                "analysis_count": len(state.analysis_results),
                "phase_timings": state.phase_timings,
                "total_time_ms": total_time,
                "errors": state.errors
            }
            
        except Exception as e:
            logger.error(f"Investigation failed: {e}", exc_info=True)
            state.errors.append(str(e))
            
            return {
                "status": "failed",
                "investigation_id": state.investigation_id,
                "question": question,
                "error": str(e),
                "phase_failed": state.current_phase.value,
                "phase_timings": state.phase_timings,
                "errors": state.errors
            }
    
    def cleanup(self):
        """Clean up any active threads."""
        for thread_id in self._active_threads:
            try:
                self.client.agents.delete_thread(thread_id)
            except:
                pass
        self._active_threads.clear()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()
        return False


# ============================================================================
# CONVENIENCE FUNCTION
# ============================================================================

async def run_investigation(
    question: str,
    tool_handlers: Dict[str, Callable] = None,
    verbose: bool = True
) -> Dict[str, Any]:
    """
    Convenience function to run an investigation.
    
    Args:
        question: Business question
        tool_handlers: Optional tool handlers
        verbose: Print progress
        
    Returns:
        Investigation results
    """
    def on_phase(phase: Phase, message: str):
        if verbose:
            print(f"📊 {phase.value.upper()}: {message}")
    
    def on_response(agent: str, response: str):
        if verbose:
            print(f"   🤖 {agent}: {response[:100]}...")
    
    orchestrator = ManualAgentOrchestrator(
        tool_handlers=tool_handlers,
        on_phase_update=on_phase,
        on_agent_response=on_response
    )
    
    try:
        result = await orchestrator.investigate(question)
        return result
    finally:
        orchestrator.cleanup()
