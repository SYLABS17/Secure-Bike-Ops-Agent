"""
Grafiti Client
===============

Client for the Grafiti knowledge graph service located at c:\Grafiti.
Connects to the FastAPI backend and provides knowledge graph search capabilities.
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


class SearchType(str, Enum):
    """Knowledge graph search types."""
    SEMANTIC = "semantic"
    TEMPORAL = "temporal"
    HYBRID = "hybrid"
    ENTITY = "entity"
    RELATIONSHIP = "relationship"


@dataclass
class Entity:
    """A knowledge graph entity."""
    id: str
    name: str
    entity_type: str
    description: str = ""
    properties: Dict[str, Any] = field(default_factory=dict)
    source: str = "grafiti"
    confidence: float = 1.0
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


@dataclass
class Relationship:
    """A relationship between entities."""
    id: str
    source_id: str
    target_id: str
    relationship_type: str
    properties: Dict[str, Any] = field(default_factory=dict)
    weight: float = 1.0
    timestamp: Optional[str] = None


@dataclass 
class TemporalFact:
    """A temporal fact from the knowledge graph."""
    id: str
    fact: str
    subject: str
    predicate: str
    obj: str
    valid_from: Optional[str] = None
    valid_to: Optional[str] = None
    confidence: float = 0.8
    source: str = "grafiti"


@dataclass
class SearchResult:
    """A search result from Grafiti."""
    query: str
    answer: str
    entities: List[Entity]
    relationships: List[Relationship]
    facts: List[TemporalFact]
    search_type: SearchType
    processing_time_ms: int
    total_results: int
    confidence: float = 0.8
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    error: Optional[str] = None


class GrafitiClient:
    """
    Client for the Grafiti knowledge graph service.
    
    Connects to the FastAPI service at c:\Grafiti to perform
    knowledge graph searches, entity lookups, and temporal queries.
    
    Usage:
        client = GrafitiClient()
        result = await client.search("What caused the revenue drop?")
    """
    
    DEFAULT_BASE_URL = "http://localhost:8002"  # Grafiti typically runs on 8002
    
    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout: int = 60
    ):
        """
        Initialize the Grafiti client.
        
        Args:
            base_url: Base URL of Grafiti service (default: http://localhost:8002)
            api_key: Optional API key for authentication
            timeout: Request timeout in seconds
        """
        self.base_url = base_url or os.getenv("GRAFITI_URL", self.DEFAULT_BASE_URL)
        self.api_key = api_key or os.getenv("GRAFITI_API_KEY")
        self.timeout = timeout
        
        self._session: Optional[aiohttp.ClientSession] = None
        
        logger.info(f"GrafitiClient initialized: {self.base_url}")
    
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
        """Check if Grafiti service is healthy."""
        try:
            session = await self._get_session()
            async with session.get(f"{self.base_url}/health") as response:
                return response.status == 200
        except Exception as e:
            logger.warning(f"Grafiti health check failed: {e}")
            return False
    
    async def search(
        self,
        query: str,
        search_type: SearchType = SearchType.HYBRID,
        limit: int = 10,
        include_graph: bool = True
    ) -> SearchResult:
        """
        Search the knowledge graph.
        
        Args:
            query: Search query
            search_type: Type of search to perform
            limit: Maximum results to return
            include_graph: Include graph relationships
            
        Returns:
            SearchResult with entities, relationships, and facts
        """
        logger.info(f"Grafiti search: {query[:50]}...")
        start_time = datetime.now()
        
        try:
            session = await self._get_session()
            
            # Use the actual Grafiti API endpoint format
            payload = {
                "query": query,
                "num_results": limit,
                "include_communities": True
            }
            
            async with session.post(f"{self.base_url}/api/v1/search/", json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    # Parse entities from Grafiti's actual response format
                    entities = []
                    for ent in data.get("entities", []):
                        entities.append(Entity(
                            id=ent.get("uuid", ent.get("id", "")),
                            name=ent.get("name", ""),
                            entity_type=ent.get("entity_type", ent.get("type", "unknown")),
                            description=ent.get("summary", ent.get("description", "")),
                            properties=ent.get("properties", {}),
                            confidence=ent.get("confidence", 1.0),
                            created_at=ent.get("created_at"),
                            updated_at=ent.get("updated_at")
                        ))
                    
                    # Parse edges/relationships from Grafiti's actual format
                    relationships = []
                    for edge in data.get("edges", data.get("relationships", [])):
                        relationships.append(Relationship(
                            id=edge.get("uuid", edge.get("id", "")),
                            source_id=edge.get("source_entity", edge.get("source_id", "")),
                            target_id=edge.get("target_entity", edge.get("target_id", "")),
                            relationship_type=edge.get("type", "related_to"),
                            properties={},
                            weight=edge.get("score", 1.0),
                            timestamp=str(edge.get("t_valid")) if edge.get("t_valid") else None
                        ))
                    
                    # Parse facts from edges (Grafiti stores facts in edges)
                    facts = []
                    for edge in data.get("edges", []):
                        if edge.get("fact"):
                            facts.append(TemporalFact(
                                id=edge.get("uuid", ""),
                                fact=edge.get("fact", ""),
                                subject=edge.get("source_entity", ""),
                                predicate="relates_to",
                                obj=edge.get("target_entity", ""),
                                valid_from=str(edge.get("t_valid")) if edge.get("t_valid") else None,
                                valid_to=str(edge.get("t_invalid")) if edge.get("t_invalid") else None,
                                confidence=edge.get("score", 0.8)
                            ))
                    
                    # Also add community summaries as context
                    for comm in data.get("communities", []):
                        facts.append(TemporalFact(
                            id=comm.get("uuid", ""),
                            fact=f"[Community: {comm.get('name', 'Unknown')}] {comm.get('summary', '')}",
                            subject=comm.get("name", ""),
                            predicate="summarizes",
                            obj=f"{comm.get('member_count', 0)} members",
                            confidence=1.0
                        ))
                    
                    processing_time = int((datetime.now() - start_time).total_seconds() * 1000)
                    search_time = data.get("search_time_ms", processing_time)
                    
                    return SearchResult(
                        query=query,
                        answer=data.get("answer", ""),  # Build answer from context if needed
                        entities=entities,
                        relationships=relationships,
                        facts=facts,
                        search_type=search_type,
                        processing_time_ms=int(search_time),
                        total_results=data.get("total_results", len(entities) + len(facts)),
                        confidence=0.8 if entities or facts else 0.3
                    )
                else:
                    error_text = await response.text()
                    logger.error(f"Grafiti error: {response.status} - {error_text}")
                    return SearchResult(
                        query=query,
                        answer="",
                        entities=[],
                        relationships=[],
                        facts=[],
                        search_type=search_type,
                        processing_time_ms=0,
                        total_results=0,
                        error=f"HTTP {response.status}: {error_text}"
                    )
                    
        except aiohttp.ClientConnectorError:
            logger.warning("Grafiti service not available, using fallback")
            return await self._fallback_search(query, search_type)
        except Exception as e:
            logger.error(f"Grafiti error: {e}")
            return SearchResult(
                query=query,
                answer="",
                entities=[],
                relationships=[],
                facts=[],
                search_type=search_type,
                processing_time_ms=0,
                total_results=0,
                error=str(e)
            )
    
    async def _fallback_search(self, query: str, search_type: SearchType) -> SearchResult:
        """Fallback search when service is not available."""
        return SearchResult(
            query=query,
            answer=f"""**Knowledge Graph Results for: "{query}"**

*Note: Grafiti service is not currently running. Start it with:*
```
cd c:\\Grafiti\\src
python main.py
```

**Knowledge Graph Insights:**
- Grafiti provides temporal knowledge graph capabilities
- Entities and relationships can reveal hidden connections
- Temporal queries show how facts change over time

**Recommended Next Steps:**
1. Start the Grafiti service for knowledge graph queries
2. Ingest relevant data into the graph
3. Use entity and relationship queries for deeper insights""",
            entities=[
                Entity(
                    id="placeholder_1",
                    name="Start Grafiti Service",
                    entity_type="action",
                    description="Run 'python main.py' in c:\\Grafiti\\src to start the service",
                    properties={"priority": "high"}
                )
            ],
            relationships=[],
            facts=[
                TemporalFact(
                    id="fact_1",
                    fact="Grafiti service provides temporal knowledge graph capabilities",
                    subject="Grafiti",
                    predicate="provides",
                    obj="temporal knowledge graph",
                    confidence=1.0
                )
            ],
            search_type=search_type,
            processing_time_ms=0,
            total_results=1,
            confidence=0.3
        )
    
    async def get_entities(
        self,
        entity_type: Optional[str] = None,
        limit: int = 50
    ) -> List[Entity]:
        """
        Get entities from the knowledge graph.
        
        Args:
            entity_type: Filter by entity type
            limit: Maximum entities to return
            
        Returns:
            List of Entity objects
        """
        try:
            session = await self._get_session()
            
            params = {"limit": limit}
            if entity_type:
                params["entity_type"] = entity_type
            
            async with session.get(f"{self.base_url}/api/v1/entities/", params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    # Handle both list and dict responses
                    entities_list = data if isinstance(data, list) else data.get("entities", data.get("items", []))
                    return [
                        Entity(
                            id=e.get("uuid", e.get("id", "")),
                            name=e.get("name", ""),
                            entity_type=e.get("entity_type", e.get("type", "unknown")),
                            description=e.get("summary", e.get("description", "")),
                            properties=e.get("properties", {})
                        )
                        for e in entities_list
                    ]
        except Exception as e:
            logger.error(f"Get entities error: {e}")
        
        return []
    
    async def get_entity(self, entity_id: str) -> Optional[Entity]:
        """Get a specific entity by ID."""
        try:
            session = await self._get_session()
            
            async with session.get(f"{self.base_url}/api/v1/entities/{entity_id}") as response:
                if response.status == 200:
                    e = await response.json()
                    return Entity(
                        id=e.get("uuid", e.get("id", "")),
                        name=e.get("name", ""),
                        entity_type=e.get("entity_type", e.get("type", "unknown")),
                        description=e.get("summary", e.get("description", "")),
                        properties=e.get("properties", {})
                    )
        except Exception as e:
            logger.error(f"Get entity error: {e}")
        
        return None
    
    async def temporal_query(
        self,
        query: str,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None
    ) -> SearchResult:
        """
        Perform a temporal query.
        
        Args:
            query: Search query
            start_time: Start of time range (ISO format)
            end_time: End of time range (ISO format)
            
        Returns:
            SearchResult with temporal facts
        """
        try:
            session = await self._get_session()
            
            payload = {
                "query": query,
                "start_time": start_time,
                "end_time": end_time
            }
            
            async with session.post(f"{self.base_url}/temporal/query", json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    facts = [
                        TemporalFact(
                            id=f.get("id", ""),
                            fact=f.get("fact", ""),
                            subject=f.get("subject", ""),
                            predicate=f.get("predicate", ""),
                            obj=f.get("object", ""),
                            valid_from=f.get("valid_from"),
                            valid_to=f.get("valid_to"),
                            confidence=f.get("confidence", 0.8)
                        )
                        for f in data.get("facts", [])
                    ]
                    
                    return SearchResult(
                        query=query,
                        answer=data.get("answer", ""),
                        entities=[],
                        relationships=[],
                        facts=facts,
                        search_type=SearchType.TEMPORAL,
                        processing_time_ms=0,
                        total_results=len(facts)
                    )
        except Exception as e:
            logger.error(f"Temporal query error: {e}")
        
        return SearchResult(
            query=query,
            answer="",
            entities=[],
            relationships=[],
            facts=[],
            search_type=SearchType.TEMPORAL,
            processing_time_ms=0,
            total_results=0,
            error="Temporal query failed"
        )


# Convenience function
async def quick_search(query: str, **kwargs) -> SearchResult:
    """Quick search helper."""
    client = GrafitiClient(**kwargs)
    try:
        return await client.search(query)
    finally:
        await client.close()
