"""
RCA Orchestrator
================

Clean, simple orchestrator for running Root Cause Analysis investigations
using the multi-agent system.
"""

import logging
import asyncio
import time
import uuid
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum

from src.clients.azure_ai_client import AzureAIClient
from src.agents.registry import AgentRegistry
from src.config.settings import settings

logger = logging.getLogger(__name__)


class Phase(Enum):
    """Investigation phases."""
    DATA_RETRIEVAL = "data_retrieval"
    HYPOTHESIS_GENERATION = "hypothesis_generation"
    ANALYSIS = "analysis"
    VALIDATION = "validation"
    SYNTHESIS = "synthesis"
    REPORTING = "reporting"
    COMPLETE = "complete"


@dataclass
class InvestigationResult:
    """Results from an RCA investigation."""
    investigation_id: str
    question: str
    status: str = "pending"
    
    # Phase outputs
    data_summary: str = ""
    hypotheses: str = ""
    analysis: str = ""
    validation: str = ""
    insights: str = ""
    report: str = ""
    
    # Metadata
    phase_timings: Dict[str, int] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "investigation_id": self.investigation_id,
            "question": self.question,
            "status": self.status,
            "data_summary": self.data_summary,
            "hypotheses": self.hypotheses,
            "analysis": self.analysis,
            "validation": self.validation,
            "insights": self.insights,
            "report": self.report,
            "phase_timings": self.phase_timings,
            "errors": self.errors
        }


class RCAOrchestrator:
    """
    Orchestrator for Root Cause Analysis investigations.
    
    Coordinates multiple specialized agents through the investigation flow:
    1. Data Retrieval - Gather relevant business data
    2. Hypothesis Generation - Generate testable hypotheses
    3. Analysis - Statistical analysis of hypotheses
    4. Validation - Quality check of findings
    5. Synthesis - Connect insights across analyses
    6. Reporting - Generate executive report
    """
    
    def __init__(
        self,
        on_phase_update: Callable[[Phase, str], None] = None,
        on_agent_response: Callable[[str, str], None] = None
    ):
        """
        Initialize the orchestrator.
        
        Args:
            on_phase_update: Callback when phase changes (phase, message)
            on_agent_response: Callback when agent responds (role, response)
        """
        self.client = AzureAIClient()
        self.registry = AgentRegistry(client=self.client)
        self.on_phase_update = on_phase_update
        self.on_agent_response = on_agent_response
        
        # Discover agents on init
        self.registry.discover()
        
    def _notify_phase(self, phase: Phase, message: str):
        """Notify about phase change."""
        logger.info(f"Phase: {phase.value} - {message}")
        if self.on_phase_update:
            self.on_phase_update(phase, message)
            
    def _notify_response(self, role: str, response: str):
        """Notify about agent response."""
        if self.on_agent_response:
            self.on_agent_response(role, response[:1000])
    
    async def _call_agent(self, role: str, message: str) -> str:
        """
        Call an agent by role.
        
        Args:
            role: Agent role (e.g., 'data_retrieval')
            message: Message to send
            
        Returns:
            Agent's response
        """
        agent_id = self.registry.get_agent_id(role)
        
        if not agent_id:
            logger.warning(f"No agent found for role: {role}, using direct chat")
            return self.client.chat_completion([
                {"role": "system", "content": f"You are a helpful assistant for {role}."},
                {"role": "user", "content": message}
            ])
        
        logger.info(f"Calling agent: {role}")
        response = await self.client.run_agent(agent_id, message)
        self._notify_response(role, response)
        return response
    
    async def investigate(
        self,
        question: str,
        skip_validation: bool = False,
        skip_synthesis: bool = False
    ) -> InvestigationResult:
        """
        Run a full RCA investigation.
        
        Args:
            question: Business question to investigate
            skip_validation: Skip the validation phase
            skip_synthesis: Skip the synthesis phase
            
        Returns:
            InvestigationResult with all outputs
        """
        result = InvestigationResult(
            investigation_id=str(uuid.uuid4())[:8],
            question=question
        )
        
        logger.info(f"Starting investigation: {result.investigation_id}")
        logger.info(f"Question: {question}")
        
        try:
            # Phase 1: Data Retrieval
            self._notify_phase(Phase.DATA_RETRIEVAL, "Retrieving business data...")
            start = time.time()
            
            data_prompt = f"""
You are investigating: "{question}"

Please retrieve and analyze the relevant business data.
Query the data to find:
1. Key metrics and their current values vs baseline
2. Breakdown by main dimensions (product, region, channel, etc.)
3. Recent trends and changes
4. Any anomalies or outliers

Provide a structured summary of the data.
"""
            result.data_summary = await self._call_agent("data_retrieval", data_prompt)
            result.phase_timings["data_retrieval"] = int((time.time() - start) * 1000)
            
            # Phase 2: Hypothesis Generation
            self._notify_phase(Phase.HYPOTHESIS_GENERATION, "Generating hypotheses...")
            start = time.time()
            
            hypothesis_prompt = f"""
Investigation Question: {question}

Available Data:
{result.data_summary[:3000]}

Generate 5-10 testable hypotheses using:
- 5 Whys analysis
- Fishbone (Ishikawa) diagram thinking
- Mix/Volume/Rate decomposition

For each hypothesis provide:
1. Clear statement
2. Category (mix/volume/rate/temporal/external)
3. How to test it
4. Prior probability (high/medium/low)
"""
            result.hypotheses = await self._call_agent("hypothesis_generator", hypothesis_prompt)
            result.phase_timings["hypothesis_generation"] = int((time.time() - start) * 1000)
            
            # Phase 3: Analysis
            self._notify_phase(Phase.ANALYSIS, "Performing statistical analysis...")
            start = time.time()
            
            analysis_prompt = f"""
Perform Root Cause Analysis for: "{question}"

Hypotheses to test:
{result.hypotheses[:2500]}

Data available:
{result.data_summary[:2000]}

Apply these methods:
1. Pareto Analysis - identify vital few (80/20)
2. Contribution Analysis - decompose by volume/mix/rate
3. Anomaly Detection - find statistical outliers
4. Trend Analysis - identify change points

Quantify all findings with specific numbers.
Rank root causes by contribution to the issue.
"""
            result.analysis = await self._call_agent("rca_analyst", analysis_prompt)
            result.phase_timings["analysis"] = int((time.time() - start) * 1000)
            
            # Phase 4: Validation (optional)
            if not skip_validation:
                self._notify_phase(Phase.VALIDATION, "Validating findings...")
                start = time.time()
                
                validation_prompt = f"""
Validate these RCA findings:

Question: {question}

Analysis Results:
{result.analysis[:2500]}

Check for:
1. Data quality issues
2. Statistical validity
3. Logical fallacies
4. Alternative explanations
5. Potential biases

Provide confidence level and any caveats.
"""
                result.validation = await self._call_agent("validator", validation_prompt)
                result.phase_timings["validation"] = int((time.time() - start) * 1000)
            
            # Phase 5: Synthesis (optional)
            if not skip_synthesis:
                self._notify_phase(Phase.SYNTHESIS, "Synthesizing insights...")
                start = time.time()
                
                synthesis_prompt = f"""
Synthesize insights from this RCA investigation:

Question: {question}

Analysis:
{result.analysis[:2000]}

Validation:
{result.validation[:1000] if result.validation else 'Not performed'}

Identify:
1. Patterns across analyses
2. Underlying themes
3. Strategic implications
4. Key "aha moments"
"""
                result.insights = await self._call_agent("insight_synthesizer", synthesis_prompt)
                result.phase_timings["synthesis"] = int((time.time() - start) * 1000)
            
            # Phase 6: Report Generation
            self._notify_phase(Phase.REPORTING, "Generating executive report...")
            start = time.time()
            
            report_prompt = f"""
Create an executive RCA report for: "{question}"

Data Summary:
{result.data_summary[:1500]}

Key Analysis:
{result.analysis[:2000]}

Insights:
{result.insights[:1000] if result.insights else result.analysis[:1000]}

Structure:
1. EXECUTIVE SUMMARY (1 paragraph with key finding and recommendation)
2. ROOT CAUSES (ranked by impact with evidence)
3. RECOMMENDATIONS (immediate, short-term, long-term)
4. CONFIDENCE & CAVEATS
"""
            result.report = await self._call_agent("report_generator", report_prompt)
            result.phase_timings["reporting"] = int((time.time() - start) * 1000)
            
            result.status = "complete"
            self._notify_phase(Phase.COMPLETE, "Investigation complete!")
            
        except Exception as e:
            logger.error(f"Investigation failed: {e}")
            result.status = "failed"
            result.errors.append(str(e))
            
        return result
