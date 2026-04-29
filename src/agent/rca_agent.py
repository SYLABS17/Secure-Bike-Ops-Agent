"""
RCA Agent - Core Orchestration
Main agent that coordinates analysis using Azure AI Foundry
"""

import json
import logging
from typing import Optional, Dict, Any, List, Callable
from dataclasses import dataclass, field
from datetime import datetime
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


@dataclass
class RCAContext:
    """Context for RCA investigation."""
    question: str
    metric: Optional[str] = None
    baseline_period: Optional[str] = None
    comparison_period: Optional[str] = None
    dimensions_to_analyze: List[str] = field(default_factory=list)
    filters: Dict[str, Any] = field(default_factory=dict)
    max_hypotheses: int = 10
    max_root_causes: int = 5


@dataclass
class RootCause:
    """Identified root cause."""
    rank: int
    description: str
    impact: float
    impact_pct: float
    confidence: str
    evidence: List[str]
    dimension: Optional[str] = None
    dimension_value: Optional[Any] = None


@dataclass
class RCAResult:
    """Result of RCA investigation."""
    question: str
    executive_summary: str
    root_causes: List[RootCause]
    recommendations: List[str]
    supporting_data: Dict[str, Any]
    caveats: List[str]
    analysis_steps: List[str]
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


class RCAAgent:
    """
    Root Cause Analysis Agent powered by Azure AI Foundry.
    
    This agent orchestrates the RCA process:
    1. Accepts natural language questions about business metrics
    2. Generates hypotheses about potential causes
    3. Uses tools to query data and perform analysis
    4. Synthesizes findings into ranked root causes
    5. Provides actionable recommendations
    """
    
    def __init__(
        self,
        project_connection_string: str,
        model_deployment: str = "gpt-4o",
        agent_name: str = "rca-agent",
        tools: Optional[List[Callable]] = None,
        system_prompt: Optional[str] = None
    ):
        """
        Initialize RCA Agent.
        
        Args:
            project_connection_string: Azure AI Foundry project connection string
            model_deployment: Model deployment name
            agent_name: Name for the agent
            tools: List of tool functions to register
            system_prompt: Custom system prompt (or use default)
        """
        self.project_connection_string = project_connection_string
        self.model_deployment = model_deployment
        self.agent_name = agent_name
        
        # Initialize Azure AI client
        self.client = AIProjectClient.from_connection_string(
            conn_str=project_connection_string,
            credential=DefaultAzureCredential()
        )
        
        # Load prompts
        self.prompts = self._load_prompts()
        self.system_prompt = system_prompt or self.prompts.get('system_prompt', '')
        
        # Tool registry
        self._tools: Dict[str, Callable] = {}
        self._tool_definitions: List[ToolDefinition] = []
        
        # Register provided tools
        if tools:
            for tool in tools:
                self.register_tool(tool)
        
        # Agent and thread state
        self._agent = None
        self._thread: Optional[AgentThread] = None
        
        logger.info(f"RCA Agent initialized with model: {model_deployment}")
    
    def _load_prompts(self) -> Dict[str, str]:
        """Load prompts from YAML file."""
        prompts_path = Path(__file__).parent.parent.parent / "config" / "prompts.yaml"
        if prompts_path.exists():
            with open(prompts_path, 'r') as f:
                return yaml.safe_load(f)
        return {}
    
    def register_tool(
        self,
        func: Callable,
        name: Optional[str] = None,
        description: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None
    ):
        """
        Register a tool function for the agent to use.
        
        Args:
            func: The function to register
            name: Tool name (defaults to function name)
            description: Tool description (defaults to docstring)
            parameters: JSON schema for parameters
        """
        tool_name = name or func.__name__
        tool_description = description or func.__doc__ or f"Execute {tool_name}"
        
        # Store function
        self._tools[tool_name] = func
        
        # Create tool definition
        # If parameters not provided, try to infer from type hints
        if parameters is None:
            parameters = self._infer_parameters(func)
        
        tool_def = FunctionToolDefinition(
            function=FunctionDefinition(
                name=tool_name,
                description=tool_description,
                parameters=parameters
            )
        )
        
        self._tool_definitions.append(tool_def)
        logger.info(f"Registered tool: {tool_name}")
    
    def _infer_parameters(self, func: Callable) -> Dict[str, Any]:
        """Infer parameter schema from function signature."""
        import inspect
        sig = inspect.signature(func)
        
        properties = {}
        required = []
        
        type_mapping = {
            str: "string",
            int: "integer",
            float: "number",
            bool: "boolean",
            list: "array",
            dict: "object"
        }
        
        for param_name, param in sig.parameters.items():
            if param_name in ('self', 'cls'):
                continue
            
            param_type = "string"  # default
            if param.annotation != inspect.Parameter.empty:
                param_type = type_mapping.get(param.annotation, "string")
            
            properties[param_name] = {
                "type": param_type,
                "description": f"Parameter: {param_name}"
            }
            
            if param.default == inspect.Parameter.empty:
                required.append(param_name)
        
        return {
            "type": "object",
            "properties": properties,
            "required": required
        }
    
    def create_agent(self) -> None:
        """Create or get the Azure AI agent."""
        if self._agent is not None:
            return
        
        logger.info(f"Creating agent: {self.agent_name}")
        
        self._agent = self.client.agents.create_agent(
            model=self.model_deployment,
            name=self.agent_name,
            instructions=self.system_prompt,
            tools=self._tool_definitions if self._tool_definitions else None
        )
        
        logger.info(f"Agent created with ID: {self._agent.id}")
    
    def create_thread(self) -> AgentThread:
        """Create a new conversation thread."""
        self._thread = self.client.agents.create_thread()
        logger.info(f"Thread created with ID: {self._thread.id}")
        return self._thread
    
    def _handle_tool_calls(self, run: ThreadRun) -> List[ToolOutput]:
        """
        Handle tool calls from the agent.
        
        Args:
            run: Current thread run with tool calls
            
        Returns:
            List of tool outputs
        """
        tool_outputs = []
        
        for tool_call in run.required_action.submit_tool_outputs.tool_calls:
            if isinstance(tool_call, RequiredFunctionToolCall):
                func_name = tool_call.function.name
                func_args = json.loads(tool_call.function.arguments)
                
                logger.info(f"Executing tool: {func_name} with args: {func_args}")
                
                if func_name in self._tools:
                    try:
                        result = self._tools[func_name](**func_args)
                        # Convert result to string if needed
                        if not isinstance(result, str):
                            result = json.dumps(result, default=str)
                        
                        tool_outputs.append(ToolOutput(
                            tool_call_id=tool_call.id,
                            output=result
                        ))
                        logger.info(f"Tool {func_name} completed successfully")
                        
                    except Exception as e:
                        logger.error(f"Tool {func_name} failed: {e}")
                        tool_outputs.append(ToolOutput(
                            tool_call_id=tool_call.id,
                            output=json.dumps({"error": str(e)})
                        ))
                else:
                    logger.warning(f"Unknown tool requested: {func_name}")
                    tool_outputs.append(ToolOutput(
                        tool_call_id=tool_call.id,
                        output=json.dumps({"error": f"Unknown tool: {func_name}"})
                    ))
        
        return tool_outputs
    
    def investigate(
        self,
        context: RCAContext,
        verbose: bool = False
    ) -> RCAResult:
        """
        Perform RCA investigation.
        
        Args:
            context: RCA context with question and parameters
            verbose: Print progress updates
            
        Returns:
            RCAResult with findings
        """
        # Ensure agent exists
        self.create_agent()
        
        # Create new thread for this investigation
        self.create_thread()
        
        # Build investigation prompt
        investigation_prompt = self._build_investigation_prompt(context)
        
        if verbose:
            print(f"Starting RCA investigation: {context.question}")
        
        # Send initial message
        self.client.agents.create_message(
            thread_id=self._thread.id,
            role=MessageRole.USER,
            content=investigation_prompt
        )
        
        # Run the agent
        run = self.client.agents.create_run(
            thread_id=self._thread.id,
            agent_id=self._agent.id
        )
        
        analysis_steps = []
        
        # Process until complete
        while run.status in [RunStatus.QUEUED, RunStatus.IN_PROGRESS, RunStatus.REQUIRES_ACTION]:
            if run.status == RunStatus.REQUIRES_ACTION:
                # Handle tool calls
                tool_outputs = self._handle_tool_calls(run)
                
                for output in tool_outputs:
                    analysis_steps.append(f"Executed tool, got result")
                
                # Submit tool outputs
                run = self.client.agents.submit_tool_outputs_to_run(
                    thread_id=self._thread.id,
                    run_id=run.id,
                    tool_outputs=tool_outputs
                )
            else:
                # Wait and check again
                import time
                time.sleep(1)
                run = self.client.agents.get_run(
                    thread_id=self._thread.id,
                    run_id=run.id
                )
            
            if verbose:
                print(f"  Status: {run.status}")
        
        # Get final response
        if run.status == RunStatus.COMPLETED:
            messages = self.client.agents.list_messages(thread_id=self._thread.id)
            
            # Get the last assistant message
            assistant_messages = [
                m for m in messages.data
                if m.role == MessageRole.ASSISTANT
            ]
            
            if assistant_messages:
                final_response = assistant_messages[0].content[0].text.value
                return self._parse_response(context, final_response, analysis_steps)
        
        # Handle failure
        logger.error(f"Investigation failed with status: {run.status}")
        return RCAResult(
            question=context.question,
            executive_summary="Investigation failed to complete.",
            root_causes=[],
            recommendations=["Please try again or refine your question."],
            supporting_data={},
            caveats=["Analysis did not complete successfully."],
            analysis_steps=analysis_steps
        )
    
    def _build_investigation_prompt(self, context: RCAContext) -> str:
        """Build the investigation prompt from context."""
        prompt_parts = [
            f"Please investigate the following business question:\n\n{context.question}"
        ]
        
        if context.metric:
            prompt_parts.append(f"\nPrimary metric to analyze: {context.metric}")
        
        if context.baseline_period:
            prompt_parts.append(f"Baseline period: {context.baseline_period}")
        
        if context.comparison_period:
            prompt_parts.append(f"Comparison period: {context.comparison_period}")
        
        if context.dimensions_to_analyze:
            dims = ", ".join(context.dimensions_to_analyze)
            prompt_parts.append(f"Dimensions to investigate: {dims}")
        
        if context.filters:
            filters = json.dumps(context.filters)
            prompt_parts.append(f"Additional filters: {filters}")
        
        prompt_parts.append(f"\nPlease identify up to {context.max_root_causes} root causes, ranked by impact.")
        prompt_parts.append("Provide specific, quantified findings with supporting evidence.")
        
        return "\n".join(prompt_parts)
    
    def _parse_response(
        self,
        context: RCAContext,
        response: str,
        analysis_steps: List[str]
    ) -> RCAResult:
        """Parse the agent's response into structured result."""
        # The agent should provide structured output
        # This is a simplified parser - in production, use structured output
        
        lines = response.split('\n')
        
        # Extract sections
        executive_summary = ""
        root_causes = []
        recommendations = []
        caveats = []
        
        current_section = None
        current_content = []
        
        for line in lines:
            line_lower = line.lower().strip()
            
            if 'executive summary' in line_lower or 'summary' in line_lower:
                current_section = 'summary'
                continue
            elif 'root cause' in line_lower:
                current_section = 'root_causes'
                continue
            elif 'recommendation' in line_lower:
                current_section = 'recommendations'
                continue
            elif 'caveat' in line_lower or 'limitation' in line_lower:
                current_section = 'caveats'
                continue
            
            if current_section == 'summary' and line.strip():
                executive_summary += line + " "
            elif current_section == 'root_causes' and line.strip():
                if line.strip().startswith(('-', '*', '•')) or line.strip()[0].isdigit():
                    # Try to parse as root cause
                    root_causes.append(RootCause(
                        rank=len(root_causes) + 1,
                        description=line.strip().lstrip('-*•0123456789. '),
                        impact=0.0,
                        impact_pct=0.0,
                        confidence="medium",
                        evidence=[]
                    ))
            elif current_section == 'recommendations' and line.strip():
                if line.strip().startswith(('-', '*', '•')) or line.strip()[0].isdigit():
                    recommendations.append(line.strip().lstrip('-*•0123456789. '))
            elif current_section == 'caveats' and line.strip():
                if line.strip().startswith(('-', '*', '•')) or line.strip()[0].isdigit():
                    caveats.append(line.strip().lstrip('-*•0123456789. '))
        
        # If parsing didn't work well, use the whole response as summary
        if not executive_summary:
            executive_summary = response[:500] + "..." if len(response) > 500 else response
        
        return RCAResult(
            question=context.question,
            executive_summary=executive_summary.strip(),
            root_causes=root_causes,
            recommendations=recommendations if recommendations else ["Review the analysis above for specific recommendations."],
            supporting_data={},
            caveats=caveats if caveats else ["Results should be validated with domain experts."],
            analysis_steps=analysis_steps
        )
    
    def cleanup(self):
        """Clean up agent and thread resources."""
        if self._thread:
            try:
                self.client.agents.delete_thread(self._thread.id)
                logger.info(f"Deleted thread: {self._thread.id}")
            except Exception as e:
                logger.warning(f"Failed to delete thread: {e}")
            self._thread = None
        
        if self._agent:
            try:
                self.client.agents.delete_agent(self._agent.id)
                logger.info(f"Deleted agent: {self._agent.id}")
            except Exception as e:
                logger.warning(f"Failed to delete agent: {e}")
            self._agent = None
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()
        return False
