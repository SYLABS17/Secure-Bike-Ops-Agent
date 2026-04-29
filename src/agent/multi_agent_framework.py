"""
Multi-Agent RCA Orchestration Framework
Production-grade agent orchestration with observability
"""

import asyncio
import json
import uuid
import logging
from abc import ABC, abstractmethod
from datetime import datetime
from enum import Enum
from typing import (
    Optional, Dict, Any, List, Callable, 
    TypeVar, Generic, Union, Awaitable
)
from dataclasses import dataclass, field
from contextlib import asynccontextmanager
import yaml
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (
    AgentThread,
    ThreadMessage,
    ThreadRun,
    RunStatus,
    MessageRole,
    ToolDefinition,
    FunctionToolDefinition,
    FunctionDefinition,
    ToolOutput,
    RequiredFunctionToolCall
)
from azure.identity import DefaultAzureCredential

logger = logging.getLogger(__name__)


# ==============================================================================
# ENUMS AND DATA CLASSES
# ==============================================================================

class AgentRole(Enum):
    """Roles for specialized agents."""
    ORCHESTRATOR = "orchestrator"
    DATA_RETRIEVAL = "data_retrieval"
    HYPOTHESIS_GENERATOR = "hypothesis_generator"
    RCA_ANALYST = "rca_analyst"
    REPORT_GENERATOR = "report_generator"
    VALIDATOR = "validator"
    INSIGHT_SYNTHESIZER = "insight_synthesizer"


class MessageType(Enum):
    """Types of messages between agents."""
    TASK_REQUEST = "task_request"
    TASK_RESPONSE = "task_response"
    DATA_SHARE = "data_share"
    STATUS_UPDATE = "status_update"
    ERROR = "error"
    COMPLETION = "completion"


class TaskStatus(Enum):
    """Status of agent tasks."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskPriority(Enum):
    """Priority levels for tasks."""
    CRITICAL = 1
    HIGH = 2
    MEDIUM = 3
    LOW = 4


@dataclass
class AgentMessage:
    """Message passed between agents."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    message_type: MessageType = MessageType.TASK_REQUEST
    sender: AgentRole = AgentRole.ORCHESTRATOR
    recipient: AgentRole = AgentRole.ORCHESTRATOR
    content: Dict[str, Any] = field(default_factory=dict)
    correlation_id: Optional[str] = None  # Links related messages
    priority: TaskPriority = TaskPriority.MEDIUM
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "timestamp": self.timestamp,
            "message_type": self.message_type.value,
            "sender": self.sender.value,
            "recipient": self.recipient.value,
            "content": self.content,
            "correlation_id": self.correlation_id,
            "priority": self.priority.value
        }


@dataclass
class TaskResult:
    """Result of an agent task."""
    task_id: str
    agent_role: AgentRole
    status: TaskStatus
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    duration_ms: int = 0
    token_usage: Dict[str, int] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "agent_role": self.agent_role.value,
            "status": self.status.value,
            "result": self.result,
            "error": self.error,
            "duration_ms": self.duration_ms,
            "token_usage": self.token_usage
        }


@dataclass
class InvestigationContext:
    """Shared context for an RCA investigation."""
    investigation_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    question: str = ""
    metric: Optional[str] = None
    baseline_period: Optional[str] = None
    comparison_period: Optional[str] = None
    
    # Accumulated data and findings
    raw_data: Dict[str, Any] = field(default_factory=dict)
    hypotheses: List[Dict[str, Any]] = field(default_factory=list)
    analysis_results: List[Dict[str, Any]] = field(default_factory=list)
    validated_findings: List[Dict[str, Any]] = field(default_factory=list)
    
    # Metadata
    started_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    completed_at: Optional[str] = None
    status: TaskStatus = TaskStatus.PENDING
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "investigation_id": self.investigation_id,
            "question": self.question,
            "metric": self.metric,
            "baseline_period": self.baseline_period,
            "comparison_period": self.comparison_period,
            "hypotheses_count": len(self.hypotheses),
            "analysis_results_count": len(self.analysis_results),
            "status": self.status.value,
            "started_at": self.started_at,
            "completed_at": self.completed_at
        }


# ==============================================================================
# BASE AGENT CLASS
# ==============================================================================

class BaseAgent(ABC):
    """
    Abstract base class for all agents in the system.
    """
    
    def __init__(
        self,
        client: AIProjectClient,
        role: AgentRole,
        name: str,
        model: str = "gpt-4o",
        system_prompt: str = "",
        temperature: float = 0.1,
        tools: Optional[List[ToolDefinition]] = None
    ):
        self.client = client
        self.role = role
        self.name = name
        self.model = model
        self.system_prompt = system_prompt
        self.temperature = temperature
        self.tools = tools or []
        
        self._agent = None
        self._tool_handlers: Dict[str, Callable] = {}
        
        logger.info(f"Initialized agent: {name} ({role.value})")
    
    def register_tool_handler(self, tool_name: str, handler: Callable):
        """Register a handler function for a tool."""
        self._tool_handlers[tool_name] = handler
        logger.debug(f"Registered tool handler: {tool_name}")
    
    def create(self) -> None:
        """Create the agent in Azure AI Foundry."""
        if self._agent is not None:
            return
        
        logger.info(f"Creating agent: {self.name}")
        
        self._agent = self.client.agents.create_agent(
            model=self.model,
            name=self.name,
            instructions=self.system_prompt,
            tools=self.tools if self.tools else None,
            temperature=self.temperature
        )
        
        logger.info(f"Agent created with ID: {self._agent.id}")
    
    async def process_message(
        self,
        message: AgentMessage,
        context: InvestigationContext
    ) -> TaskResult:
        """
        Process an incoming message and return result.
        
        Args:
            message: The incoming message
            context: Shared investigation context
            
        Returns:
            TaskResult with outcome
        """
        start_time = datetime.utcnow()
        task_id = message.id
        
        try:
            # Ensure agent exists
            self.create()
            
            # Create thread for this task
            thread = self.client.agents.create_thread()
            
            # Format the message content
            user_content = self._format_input(message, context)
            
            # Send message
            self.client.agents.create_message(
                thread_id=thread.id,
                role=MessageRole.USER,
                content=user_content
            )
            
            # Run the agent
            run = self.client.agents.create_run(
                thread_id=thread.id,
                agent_id=self._agent.id
            )
            
            # Process until complete
            token_usage = {"prompt_tokens": 0, "completion_tokens": 0}
            
            while run.status in [RunStatus.QUEUED, RunStatus.IN_PROGRESS, RunStatus.REQUIRES_ACTION]:
                if run.status == RunStatus.REQUIRES_ACTION:
                    tool_outputs = await self._handle_tool_calls(run, context)
                    run = self.client.agents.submit_tool_outputs_to_run(
                        thread_id=thread.id,
                        run_id=run.id,
                        tool_outputs=tool_outputs
                    )
                else:
                    await asyncio.sleep(0.5)
                    run = self.client.agents.get_run(
                        thread_id=thread.id,
                        run_id=run.id
                    )
            
            # Get result
            if run.status == RunStatus.COMPLETED:
                messages = self.client.agents.list_messages(thread_id=thread.id)
                assistant_msgs = [m for m in messages.data if m.role == MessageRole.ASSISTANT]
                
                if assistant_msgs:
                    response_text = assistant_msgs[0].content[0].text.value
                    result = self._parse_output(response_text, context)
                    
                    duration = int((datetime.utcnow() - start_time).total_seconds() * 1000)
                    
                    # Cleanup thread
                    self.client.agents.delete_thread(thread.id)
                    
                    return TaskResult(
                        task_id=task_id,
                        agent_role=self.role,
                        status=TaskStatus.COMPLETED,
                        result=result,
                        duration_ms=duration,
                        token_usage=token_usage
                    )
            
            # Handle failure
            duration = int((datetime.utcnow() - start_time).total_seconds() * 1000)
            self.client.agents.delete_thread(thread.id)
            
            return TaskResult(
                task_id=task_id,
                agent_role=self.role,
                status=TaskStatus.FAILED,
                error=f"Run ended with status: {run.status}",
                duration_ms=duration
            )
            
        except Exception as e:
            logger.error(f"Agent {self.name} failed: {e}", exc_info=True)
            duration = int((datetime.utcnow() - start_time).total_seconds() * 1000)
            
            return TaskResult(
                task_id=task_id,
                agent_role=self.role,
                status=TaskStatus.FAILED,
                error=str(e),
                duration_ms=duration
            )
    
    async def _handle_tool_calls(
        self,
        run: ThreadRun,
        context: InvestigationContext
    ) -> List[ToolOutput]:
        """Handle tool calls from the agent."""
        tool_outputs = []
        
        for tool_call in run.required_action.submit_tool_outputs.tool_calls:
            if isinstance(tool_call, RequiredFunctionToolCall):
                func_name = tool_call.function.name
                func_args = json.loads(tool_call.function.arguments)
                
                logger.info(f"Agent {self.name} calling tool: {func_name}")
                
                if func_name in self._tool_handlers:
                    try:
                        handler = self._tool_handlers[func_name]
                        if asyncio.iscoroutinefunction(handler):
                            result = await handler(context=context, **func_args)
                        else:
                            result = handler(context=context, **func_args)
                        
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
                    tool_outputs.append(ToolOutput(
                        tool_call_id=tool_call.id,
                        output=json.dumps({"error": f"Unknown tool: {func_name}"})
                    ))
        
        return tool_outputs
    
    @abstractmethod
    def _format_input(
        self,
        message: AgentMessage,
        context: InvestigationContext
    ) -> str:
        """Format input message for the agent."""
        pass
    
    @abstractmethod
    def _parse_output(
        self,
        response: str,
        context: InvestigationContext
    ) -> Dict[str, Any]:
        """Parse agent output into structured result."""
        pass
    
    def cleanup(self):
        """Delete the agent."""
        if self._agent:
            try:
                self.client.agents.delete_agent(self._agent.id)
                logger.info(f"Deleted agent: {self.name}")
            except Exception as e:
                logger.warning(f"Failed to delete agent {self.name}: {e}")
            self._agent = None


# ==============================================================================
# SPECIALIZED AGENTS
# ==============================================================================

class DataRetrievalAgent(BaseAgent):
    """Agent that retrieves data from Fabric Data Agent."""
    
    def __init__(self, client: AIProjectClient, system_prompt: str):
        super().__init__(
            client=client,
            role=AgentRole.DATA_RETRIEVAL,
            name="data-retrieval-agent",
            model="gpt-4o",
            system_prompt=system_prompt,
            temperature=0.0
        )
    
    def _format_input(self, message: AgentMessage, context: InvestigationContext) -> str:
        content = message.content
        
        prompt = f"""
        Data Retrieval Request
        ======================
        
        Investigation: {context.question}
        
        Specific Request: {content.get('request', 'Retrieve relevant data')}
        
        Time Period: {context.baseline_period} to {context.comparison_period}
        
        Dimensions of Interest: {content.get('dimensions', ['All relevant'])}
        
        Please query the Fabric Data Agent and return structured data.
        """
        
        return prompt
    
    def _parse_output(self, response: str, context: InvestigationContext) -> Dict[str, Any]:
        # Store raw data in context
        result = {
            "type": "data_retrieval",
            "response": response,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        context.raw_data[f"data_{len(context.raw_data)}"] = result
        
        return result


class HypothesisAgent(BaseAgent):
    """Agent that generates hypotheses for investigation."""
    
    def __init__(self, client: AIProjectClient, system_prompt: str):
        super().__init__(
            client=client,
            role=AgentRole.HYPOTHESIS_GENERATOR,
            name="hypothesis-generator-agent",
            model="gpt-4o",
            system_prompt=system_prompt,
            temperature=0.3
        )
    
    def _format_input(self, message: AgentMessage, context: InvestigationContext) -> str:
        content = message.content
        
        # Include any data already retrieved
        data_summary = "No data retrieved yet."
        if context.raw_data:
            data_summary = f"Available data: {len(context.raw_data)} datasets retrieved."
        
        prompt = f"""
        Hypothesis Generation Request
        ==============================
        
        Business Question: {context.question}
        
        Metric Under Investigation: {context.metric or 'To be determined'}
        
        Time Period: {context.baseline_period or 'Not specified'} vs {context.comparison_period or 'Not specified'}
        
        Data Context: {data_summary}
        
        Additional Context: {content.get('context', 'None provided')}
        
        Please generate 5-10 testable hypotheses that could explain the observed change.
        For each hypothesis, include:
        - Clear statement
        - Category (mix, volume, rate, temporal, operational, external)
        - How to test it
        - Prior probability (high/medium/low)
        - Potential impact (% of total change)
        """
        
        return prompt
    
    def _parse_output(self, response: str, context: InvestigationContext) -> Dict[str, Any]:
        result = {
            "type": "hypotheses",
            "response": response,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Store in context
        context.hypotheses.append(result)
        
        return result


class RCAAnalystAgent(BaseAgent):
    """Agent that performs statistical analysis."""
    
    def __init__(self, client: AIProjectClient, system_prompt: str, tools: List[ToolDefinition] = None):
        super().__init__(
            client=client,
            role=AgentRole.RCA_ANALYST,
            name="rca-analyst-agent",
            model="gpt-4o",
            system_prompt=system_prompt,
            temperature=0.0,
            tools=tools
        )
    
    def _format_input(self, message: AgentMessage, context: InvestigationContext) -> str:
        content = message.content
        
        prompt = f"""
        Statistical Analysis Request
        =============================
        
        Investigation: {context.question}
        
        Analysis Type: {content.get('analysis_type', 'comprehensive')}
        
        Hypothesis to Test: {content.get('hypothesis', 'General investigation')}
        
        Data Available: {json.dumps(list(context.raw_data.keys()))}
        
        Specific Request: {content.get('request', 'Perform relevant statistical analysis')}
        
        Please analyze the data and provide quantified findings.
        """
        
        return prompt
    
    def _parse_output(self, response: str, context: InvestigationContext) -> Dict[str, Any]:
        result = {
            "type": "analysis",
            "response": response,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        context.analysis_results.append(result)
        
        return result


class ReportGeneratorAgent(BaseAgent):
    """Agent that generates executive reports."""
    
    def __init__(self, client: AIProjectClient, system_prompt: str):
        super().__init__(
            client=client,
            role=AgentRole.REPORT_GENERATOR,
            name="report-generator-agent",
            model="gpt-4o",
            system_prompt=system_prompt,
            temperature=0.2
        )
    
    def _format_input(self, message: AgentMessage, context: InvestigationContext) -> str:
        # Compile all findings
        findings_summary = []
        
        for i, analysis in enumerate(context.analysis_results):
            findings_summary.append(f"Analysis {i+1}: {analysis.get('response', '')[:500]}...")
        
        prompt = f"""
        Report Generation Request
        ==========================
        
        Original Question: {context.question}
        
        Investigation Summary:
        - Hypotheses Generated: {len(context.hypotheses)}
        - Analyses Completed: {len(context.analysis_results)}
        
        Findings to Synthesize:
        {chr(10).join(findings_summary)}
        
        Please generate an executive summary report with:
        1. Executive Summary (2-3 sentences)
        2. Root Causes (ranked by impact)
        3. Supporting Evidence
        4. Recommendations (immediate, short-term, further investigation)
        5. Confidence Assessment
        """
        
        return prompt
    
    def _parse_output(self, response: str, context: InvestigationContext) -> Dict[str, Any]:
        return {
            "type": "report",
            "report": response,
            "timestamp": datetime.utcnow().isoformat(),
            "investigation_id": context.investigation_id
        }


class ValidatorAgent(BaseAgent):
    """Agent that validates findings."""
    
    def __init__(self, client: AIProjectClient, system_prompt: str):
        super().__init__(
            client=client,
            role=AgentRole.VALIDATOR,
            name="validator-agent",
            model="gpt-4o",
            system_prompt=system_prompt,
            temperature=0.0
        )
    
    def _format_input(self, message: AgentMessage, context: InvestigationContext) -> str:
        content = message.content
        
        prompt = f"""
        Validation Request
        ===================
        
        Please validate the following findings:
        
        {content.get('findings', 'No findings provided')}
        
        Check for:
        1. Data quality issues
        2. Logical fallacies
        3. Statistical validity
        4. Completeness
        
        Provide validation status and any issues found.
        """
        
        return prompt
    
    def _parse_output(self, response: str, context: InvestigationContext) -> Dict[str, Any]:
        result = {
            "type": "validation",
            "response": response,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        context.validated_findings.append(result)
        
        return result


class InsightSynthesizerAgent(BaseAgent):
    """Agent that synthesizes higher-order insights."""
    
    def __init__(self, client: AIProjectClient, system_prompt: str):
        super().__init__(
            client=client,
            role=AgentRole.INSIGHT_SYNTHESIZER,
            name="insight-synthesizer-agent",
            model="gpt-4o",
            system_prompt=system_prompt,
            temperature=0.3
        )
    
    def _format_input(self, message: AgentMessage, context: InvestigationContext) -> str:
        # Gather all findings
        all_findings = []
        
        for analysis in context.analysis_results:
            all_findings.append(analysis.get('response', '')[:300])
        
        prompt = f"""
        Insight Synthesis Request
        ==========================
        
        Investigation: {context.question}
        
        Individual Findings:
        {chr(10).join([f"- {f}" for f in all_findings])}
        
        Please synthesize these findings into higher-order insights:
        1. What patterns appear across multiple analyses?
        2. What themes connect these findings?
        3. What strategic implications emerge?
        4. What key questions should stakeholders now be asking?
        """
        
        return prompt
    
    def _parse_output(self, response: str, context: InvestigationContext) -> Dict[str, Any]:
        return {
            "type": "insights",
            "insights": response,
            "timestamp": datetime.utcnow().isoformat()
        }
