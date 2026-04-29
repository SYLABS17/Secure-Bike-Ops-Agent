"""
Fabric Agent Orchestrator
=========================

Simplified orchestrator that uses Fabric Data Agent for all data queries.
No SQL configuration needed - just point to your Fabric Data Agent!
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
import uuid

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import MessageRole, RunStatus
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
    REPORTING = "reporting"
    COMPLETE = "complete"


@dataclass
class InvestigationState:
    """State of an investigation."""
    investigation_id: str
    question: str
    current_phase: Phase = Phase.INITIALIZATION
    
    # Data from Fabric Data Agent
    fabric_data: List[Dict] = field(default_factory=list)
    hypotheses: str = ""
    analysis: str = ""
    final_report: str = ""
    
    # Metadata
    started_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    phase_timings: Dict[str, int] = field(default_factory=dict)
    data_queries: int = 0
    errors: List[str] = field(default_factory=list)


class FabricDataAgentClient:
    """Simple client for Fabric Data Agent."""
    
    FABRIC_API_BASE = "https://api.fabric.microsoft.com/v1"
    FABRIC_SCOPE = "https://api.fabric.microsoft.com/.default"
    
    def __init__(self):
        self.workspace_id = os.getenv("FABRIC_WORKSPACE_ID", "")
        self.agent_id = os.getenv("FABRIC_DATA_AGENT_ID", "")
        self.tenant_id = os.getenv("FABRIC_TENANT_ID", "")
        
        # Use DefaultAzureCredential (works with az login, managed identity, etc.)
        self._credential = DefaultAzureCredential()
        self._session_id = None
        
        if not self.workspace_id or not self.agent_id:
            logger.warning("Fabric Data Agent not fully configured")
    
    def _get_token(self) -> str:
        """Get access token."""
        token = self._credential.get_token(self.FABRIC_SCOPE)
        return token.token
    
    def query(self, question: str, context: str = None) -> Dict[str, Any]:
        """Query the Fabric Data Agent."""
        import requests
        
        url = f"{self.FABRIC_API_BASE}/workspaces/{self.workspace_id}/dataAgents/{self.agent_id}/chat"
        
        messages = []
        if context:
            messages.append({"role": "system", "content": context})
        messages.append({"role": "user", "content": question})
        
        payload = {"messages": messages}
        if self._session_id:
            payload["sessionId"] = self._session_id
        
        headers = {
            "Authorization": f"Bearer {self._get_token()}",
            "Content-Type": "application/json"
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=120)
            
            if response.status_code == 200:
                result = response.json()
                self._session_id = result.get("sessionId")
                return {
                    "success": True,
                    "response": result.get("response", result.get("message", str(result))),
                    "data": result.get("data"),
                    "sql": result.get("sqlQuery")
                }
            else:
                return {
                    "success": False,
                    "error": f"HTTP {response.status_code}: {response.text}"
                }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def reset_session(self):
        """Reset conversation session."""
        self._session_id = None


class FabricAgentOrchestrator:
    """
    Simplified orchestrator using Fabric Data Agent.
    
    This orchestrator uses a single GPT-4 agent that:
    1. Queries your Fabric Data Agent for data
    2. Generates hypotheses
    3. Analyzes findings
    4. Produces a report
    """
    
    # System prompt for the RCA agent
    RCA_SYSTEM_PROMPT = """You are an expert Root Cause Analysis (RCA) agent. Your job is to investigate 
business questions by analyzing data and identifying root causes.

When given a business question:
1. Think about what data you need to answer it
2. Formulate clear data questions to retrieve relevant information
3. Analyze the data to identify patterns and anomalies
4. Generate hypotheses about potential root causes
5. Rank root causes by their likely impact
6. Provide actionable recommendations

Always be specific with numbers and percentages. Focus on the "why" not just the "what".
Structure your analysis clearly with sections for:
- Executive Summary
- Key Findings (with data)
- Root Causes (ranked by impact)
- Recommendations
"""
    
    def __init__(
        self,
        on_phase_update: Callable[[Phase, str], None] = None,
        on_data_retrieved: Callable[[str, str], None] = None
    ):
        """Initialize orchestrator."""
        self.connection_string = os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING")
        self.on_phase_update = on_phase_update
        self.on_data_retrieved = on_data_retrieved
        
        # Initialize AI Foundry client
        self.client = AIProjectClient.from_connection_string(
            conn_str=self.connection_string,
            credential=DefaultAzureCredential()
        )
        
        # Initialize Fabric Data Agent client
        self.fabric_client = FabricDataAgentClient()
        
        # Create or get RCA agent
        self._agent_id = None
        self._thread_id = None
        
        logger.info("Fabric Agent Orchestrator initialized")
    
    def _notify_phase(self, phase: Phase, message: str):
        """Notify about phase change."""
        logger.info(f"Phase: {phase.value} - {message}")
        if self.on_phase_update:
            self.on_phase_update(phase, message)
    
    def _notify_data(self, source: str, data: str):
        """Notify about data retrieved."""
        if self.on_data_retrieved:
            self.on_data_retrieved(source, data)
    
    async def _query_fabric_data(self, question: str, state: InvestigationState) -> str:
        """Query Fabric Data Agent and return response."""
        logger.info(f"Querying Fabric Data Agent: {question[:100]}...")
        
        context = f"This is for an RCA investigation about: {state.question}"
        result = self.fabric_client.query(question, context)
        
        state.data_queries += 1
        
        if result.get("success"):
            response = result.get("response", "No response")
            data = result.get("data")
            
            # Format response
            formatted = f"**Query:** {question}\n\n**Response:** {response}"
            if data:
                formatted += f"\n\n**Data:** {json.dumps(data, indent=2)[:2000]}"
            
            state.fabric_data.append({
                "query": question,
                "response": response,
                "data": data
            })
            
            self._notify_data("Fabric Data Agent", formatted)
            return formatted
        else:
            error = result.get("error", "Unknown error")
            logger.error(f"Fabric query failed: {error}")
            return f"Data query failed: {error}"
    
    async def _create_rca_agent(self) -> str:
        """Create or get RCA agent."""
        # Check if we have a pre-configured agent ID
        agent_id = os.getenv("AGENT_RCA_ANALYST_ID")
        if agent_id:
            return agent_id
        
        # Create a new agent for this session
        model = os.getenv("AZURE_AI_MODEL_DEPLOYMENT", "gpt-4o")
        
        agent = self.client.agents.create_agent(
            model=model,
            name="rca-analyst",
            instructions=self.RCA_SYSTEM_PROMPT
        )
        
        logger.info(f"Created RCA agent: {agent.id}")
        return agent.id
    
    async def _call_agent(self, message: str, timeout: int = 180) -> str:
        """Call the RCA agent."""
        if not self._agent_id:
            self._agent_id = await self._create_rca_agent()
        
        if not self._thread_id:
            thread = self.client.agents.create_thread()
            self._thread_id = thread.id
        
        # Send message
        self.client.agents.create_message(
            thread_id=self._thread_id,
            role=MessageRole.USER,
            content=message
        )
        
        # Run agent
        run = self.client.agents.create_run(
            thread_id=self._thread_id,
            agent_id=self._agent_id
        )
        
        # Wait for completion
        start_time = time.time()
        while run.status in [RunStatus.QUEUED, RunStatus.IN_PROGRESS]:
            if time.time() - start_time > timeout:
                raise TimeoutError("Agent timed out")
            await asyncio.sleep(1)
            run = self.client.agents.get_run(
                thread_id=self._thread_id,
                run_id=run.id
            )
        
        # Get response
        if run.status == RunStatus.COMPLETED:
            messages = self.client.agents.list_messages(thread_id=self._thread_id)
            for msg in messages.data:
                if msg.role == MessageRole.ASSISTANT:
                    return msg.content[0].text.value
        
        raise RuntimeError(f"Agent run failed: {run.status}")
    
    async def investigate(self, question: str) -> Dict[str, Any]:
        """
        Run a full RCA investigation using Fabric Data Agent.
        """
        state = InvestigationState(
            investigation_id=str(uuid.uuid4())[:8],
            question=question
        )
        
        logger.info(f"Starting investigation: {state.investigation_id}")
        
        try:
            # ================================================================
            # PHASE 1: DATA RETRIEVAL
            # ================================================================
            self._notify_phase(Phase.DATA_RETRIEVAL, "Querying Fabric Data Agent...")
            state.current_phase = Phase.DATA_RETRIEVAL
            phase_start = time.time()
            
            # Generate data questions based on the investigation question
            data_questions = [
                f"What are the key metrics related to: {question}",
                f"Show me a breakdown by the main dimensions for: {question}",
                f"What are the trends over time for: {question}",
            ]
            
            data_summary = []
            for dq in data_questions:
                result = await self._query_fabric_data(dq, state)
                data_summary.append(result)
                await asyncio.sleep(0.5)  # Small delay between queries
            
            state.phase_timings["data_retrieval"] = int((time.time() - phase_start) * 1000)
            
            # ================================================================
            # PHASE 2: HYPOTHESIS GENERATION
            # ================================================================
            self._notify_phase(Phase.HYPOTHESIS_GENERATION, "Generating hypotheses...")
            state.current_phase = Phase.HYPOTHESIS_GENERATION
            phase_start = time.time()
            
            hypothesis_prompt = f"""
Based on this business question: "{question}"

And the following data retrieved from the business intelligence system:
{json.dumps([d.get('response', '') for d in state.fabric_data], indent=2)[:4000]}

Generate 5-7 testable hypotheses about what might be causing the situation.
For each hypothesis:
1. State it clearly
2. Categorize it (mix shift, volume change, rate change, external factor, operational issue)
3. Assign a prior probability (high/medium/low)
"""
            
            state.hypotheses = await self._call_agent(hypothesis_prompt)
            state.phase_timings["hypothesis_generation"] = int((time.time() - phase_start) * 1000)
            
            # ================================================================
            # PHASE 3: ANALYSIS
            # ================================================================
            self._notify_phase(Phase.ANALYSIS, "Analyzing root causes...")
            state.current_phase = Phase.ANALYSIS
            phase_start = time.time()
            
            # Ask Fabric for more specific data based on hypotheses
            analysis_question = f"Based on these hypotheses: {state.hypotheses[:1000]}... what additional data breakdown would help test them for: {question}"
            additional_data = await self._query_fabric_data(analysis_question, state)
            
            analysis_prompt = f"""
Now analyze the data to identify root causes.

Question: {question}

Hypotheses:
{state.hypotheses[:2000]}

Data Retrieved:
{json.dumps([d.get('response', '') for d in state.fabric_data], indent=2)[:4000]}

Perform:
1. Contribution analysis - which factors contribute most to the change
2. Identify the top 3-5 root causes ranked by impact
3. Quantify each root cause's contribution (percentages)
4. Note any anomalies or unexpected patterns
"""
            
            state.analysis = await self._call_agent(analysis_prompt)
            state.phase_timings["analysis"] = int((time.time() - phase_start) * 1000)
            
            # ================================================================
            # PHASE 4: REPORT GENERATION
            # ================================================================
            self._notify_phase(Phase.REPORTING, "Generating report...")
            state.current_phase = Phase.REPORTING
            phase_start = time.time()
            
            report_prompt = f"""
Generate an executive report for this RCA investigation.

Question: {question}

Analysis Findings:
{state.analysis[:3000]}

Create a well-structured report with:
1. **Executive Summary** (2-3 sentences)
2. **Root Causes** (ranked by impact with percentages)
3. **Supporting Evidence** (key data points)
4. **Recommendations**
   - Immediate actions
   - Short-term improvements  
   - Areas to investigate further
5. **Confidence Level** (high/medium/low with reasoning)

Format the report in clear markdown.
"""
            
            state.final_report = await self._call_agent(report_prompt)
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
                "hypotheses": state.hypotheses,
                "analysis": state.analysis,
                "data_queries": state.data_queries,
                "data_summary": "\n\n---\n\n".join([
                    f"**Query {i+1}:** {d.get('query', '')}\n\n{d.get('response', '')}" 
                    for i, d in enumerate(state.fabric_data)
                ]),
                "phase_timings": state.phase_timings,
                "total_time_ms": total_time,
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
                "data_queries": state.data_queries,
                "errors": state.errors + [str(e)]
            }
        finally:
            # Cleanup
            self._cleanup()
    
    def _cleanup(self):
        """Clean up resources."""
        try:
            if self._thread_id:
                self.client.agents.delete_thread(self._thread_id)
                self._thread_id = None
        except:
            pass
        
        # Reset Fabric session
        self.fabric_client.reset_session()


# ============================================================================
# CONVENIENCE FUNCTION
# ============================================================================

async def run_simple_investigation(question: str, verbose: bool = True) -> Dict[str, Any]:
    """
    Simple function to run an RCA investigation.
    
    Args:
        question: Business question to investigate
        verbose: Print progress
        
    Returns:
        Investigation results
    """
    def on_phase(phase: Phase, message: str):
        if verbose:
            print(f"📊 {phase.value.upper()}: {message}")
    
    def on_data(source: str, data: str):
        if verbose:
            print(f"   📈 Data from {source}: {data[:200]}...")
    
    orchestrator = FabricAgentOrchestrator(
        on_phase_update=on_phase,
        on_data_retrieved=on_data
    )
    
    return await orchestrator.investigate(question)


# CLI entry point
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        question = " ".join(sys.argv[1:])
    else:
        question = "Why did revenue change compared to last period?"
    
    print(f"\n🔍 Investigating: {question}\n")
    result = asyncio.run(run_simple_investigation(question))
    
    print("\n" + "="*60)
    print("📊 INVESTIGATION REPORT")
    print("="*60)
    print(result.get("report", "No report generated"))
