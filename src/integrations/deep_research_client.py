"""
Deep Research Client
=====================

Client for the DeepResearch backend service located at c:\DeepResearch.
Connects to the FastAPI backend and provides research capabilities.
"""

import asyncio
import aiohttp
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Any, List, Optional
from enum import Enum

logger = logging.getLogger(__name__)


class OrchestrationStrategy(str, Enum):
    """Research orchestration strategies."""
    PARALLEL = "parallel"
    SEQUENTIAL = "sequential"
    ADAPTIVE = "adaptive"


@dataclass
class ResearchReference:
    """A research reference/source."""
    index: int
    title: str
    url: str
    snippet: str = ""
    source: str = "web"
    source_type: str = "web"
    relevance: float = 0.5
    date_published: Optional[str] = None
    author: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    is_ai_answer: bool = False


@dataclass
class ResearchResponse:
    """Response from DeepResearch service."""
    query: str
    answer: str
    references: List[ResearchReference]
    reasoning_steps: List[str]
    confidence: float
    strategy_used: str
    processing_time_ms: int
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    error: Optional[str] = None


class DeepResearchClient:
    """
    Client for the DeepResearch backend service.
    
    Connects to the FastAPI service at c:\DeepResearch\backend to perform
    AI-powered research queries using Bing and AI Search agents.
    
    Usage:
        client = DeepResearchClient()
        result = await client.research("Why did revenue drop?")
    """
    
    DEFAULT_BASE_URL = "http://localhost:8001"  # DeepResearch typically runs on 8001
    
    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout: int = 120
    ):
        """
        Initialize the DeepResearch client.
        
        Args:
            base_url: Base URL of DeepResearch service (default: http://localhost:8001)
            api_key: Optional API key for authentication
            timeout: Request timeout in seconds
        """
        self.base_url = base_url or os.getenv("DEEP_RESEARCH_URL", self.DEFAULT_BASE_URL)
        self.api_key = api_key or os.getenv("DEEP_RESEARCH_API_KEY")
        self.timeout = timeout
        
        self._session: Optional[aiohttp.ClientSession] = None
        
        logger.info(f"DeepResearchClient initialized: {self.base_url}")
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create HTTP session."""
        if self._session is None or self._session.closed:
            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            
            timeout = aiohttp.ClientTimeout(total=self.timeout)
            self._session = aiohttp.ClientSession(headers=headers, timeout=timeout)
        
        return self._session
    
    async def close(self):
        """Close the HTTP session."""
        if self._session and not self._session.closed:
            await self._session.close()
    
    async def health_check(self) -> bool:
        """Check if DeepResearch service is healthy."""
        try:
            session = await self._get_session()
            async with session.get(f"{self.base_url}/health") as response:
                return response.status == 200
        except Exception as e:
            logger.warning(f"DeepResearch health check failed: {e}")
            return False
    
    async def research(
        self,
        query: str,
        strategy: OrchestrationStrategy = OrchestrationStrategy.PARALLEL,
        include_sources: bool = True,
        max_results: int = 10
    ) -> ResearchResponse:
        """
        Perform a research query.
        
        Args:
            query: Research query
            strategy: Orchestration strategy
            include_sources: Include source references
            max_results: Maximum results to return
            
        Returns:
            ResearchResponse with answer and references
        """
        logger.info(f"DeepResearch query: {query[:50]}...")
        start_time = datetime.now()
        
        try:
            session = await self._get_session()
            
            payload = {
                "query": query,
                "strategy": strategy.value,
                "include_sources": include_sources,
                "max_results": max_results
            }
            
            async with session.post(f"{self.base_url}/api/v1/research", json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    # Parse references from reference_data (actual API field name)
                    references = []
                    for ref in data.get("reference_data", data.get("references", [])) or []:
                        references.append(ResearchReference(
                            index=ref.get("index", 0),
                            title=ref.get("title", ""),
                            url=ref.get("url", ""),
                            snippet=ref.get("snippet", ""),
                            source=ref.get("source", "web"),
                            source_type=ref.get("source_type", "web"),
                            relevance=ref.get("relevance", 0.5),
                            date_published=ref.get("date_published"),
                            author=ref.get("author"),
                            tags=ref.get("tags", []),
                            is_ai_answer=ref.get("is_ai_answer", False)
                        ))
                    
                    # Also parse from sources if reference_data not available
                    if not references:
                        for i, src in enumerate(data.get("sources", []) or []):
                            references.append(ResearchReference(
                                index=i + 1,
                                title=src.get("title", src.get("name", f"Source {i+1}")),
                                url=src.get("url", src.get("link", "")),
                                snippet=src.get("snippet", src.get("description", "")),
                                source="web",
                                source_type="web",
                                relevance=src.get("score", 0.5)
                            ))
                    
                    processing_time = int((datetime.now() - start_time).total_seconds() * 1000)
                    
                    return ResearchResponse(
                        query=query,
                        answer=data.get("report", data.get("answer", data.get("response", ""))),
                        references=references,
                        reasoning_steps=data.get("reasoning_steps", []),
                        confidence=data.get("confidence", 0.8),
                        strategy_used=data.get("strategy_used", strategy.value),
                        processing_time_ms=processing_time
                    )
                else:
                    error_text = await response.text()
                    logger.error(f"DeepResearch error: {response.status} - {error_text}")
                    return ResearchResponse(
                        query=query,
                        answer="",
                        references=[],
                        reasoning_steps=[],
                        confidence=0.0,
                        strategy_used=strategy.value,
                        processing_time_ms=0,
                        error=f"HTTP {response.status}: {error_text}"
                    )
                    
        except aiohttp.ClientConnectorError:
            logger.warning("DeepResearch service not available, using fallback")
            return await self._fallback_research(query)
        except Exception as e:
            logger.error(f"DeepResearch error: {e}")
            return ResearchResponse(
                query=query,
                answer="",
                references=[],
                reasoning_steps=[],
                confidence=0.0,
                strategy_used=strategy.value,
                processing_time_ms=0,
                error=str(e)
            )
    
    async def _fallback_research(self, query: str) -> ResearchResponse:
        """Fallback research when service is not available."""
        # Provide meaningful fallback response
        return ResearchResponse(
            query=query,
            answer=f"""**Research Summary for: "{query}"**

*Note: DeepResearch service is not currently running. Start it with:*
```
cd c:\\DeepResearch\\backend
python main.py
```

**General Insights:**
- Root cause analysis typically requires examining multiple data dimensions
- Common factors include seasonal patterns, market changes, and operational issues
- Data-driven analysis helps identify statistically significant contributors

**Recommended Next Steps:**
1. Start the DeepResearch service for live web research
2. Use RCA Agent for data-driven analysis
3. Enable Grafiti for knowledge graph insights""",
            references=[
                ResearchReference(
                    index=1,
                    title="Start DeepResearch Service",
                    url="file:///c:/DeepResearch/backend/main.py",
                    snippet="Run 'python main.py' in c:\\DeepResearch\\backend to start the service",
                    source="local",
                    source_type="documentation",
                    relevance=1.0
                )
            ],
            reasoning_steps=[
                "DeepResearch service not available",
                "Providing offline guidance",
                "Suggest starting the service for full functionality"
            ],
            confidence=0.3,
            strategy_used="fallback",
            processing_time_ms=0
        )
    
    async def stream_research(
        self,
        query: str,
        strategy: OrchestrationStrategy = OrchestrationStrategy.PARALLEL
    ):
        """
        Stream research results (if supported by backend).
        
        Args:
            query: Research query
            strategy: Orchestration strategy
            
        Yields:
            Chunks of research response
        """
        try:
            session = await self._get_session()
            
            payload = {
                "query": query,
                "strategy": strategy.value,
                "stream": True
            }
            
            async with session.post(f"{self.base_url}/research/stream", json=payload) as response:
                async for chunk in response.content.iter_any():
                    yield chunk.decode('utf-8')
                    
        except Exception as e:
            logger.error(f"Stream research error: {e}")
            yield f"Error: {str(e)}"


# Convenience function
async def quick_research(query: str, **kwargs) -> ResearchResponse:
    """Quick research helper."""
    client = DeepResearchClient(**kwargs)
    try:
        return await client.research(query)
    finally:
        await client.close()
