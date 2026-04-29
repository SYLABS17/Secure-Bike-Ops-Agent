"""
Grafiti Knowledge Graph Agent
==============================

Integrates with Grafiti for graph-based knowledge management.
Grafiti is a graph-based memory system that provides:
- Entity extraction and linking
- Relationship mapping
- Temporal knowledge tracking
- Context-aware retrieval

Reference: https://github.com/getzep/graphiti

This module provides:
- Knowledge graph construction from analysis results
- Entity relationship extraction
- Graph-based context retrieval
- Visualization data generation
"""

import asyncio
import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple, Callable
from enum import Enum
import hashlib

logger = logging.getLogger(__name__)


class EntityType(Enum):
    """Types of entities in the knowledge graph."""
    METRIC = "metric"
    DIMENSION = "dimension"
    ROOT_CAUSE = "root_cause"
    HYPOTHESIS = "hypothesis"
    RECOMMENDATION = "recommendation"
    INSIGHT = "insight"
    TIME_PERIOD = "time_period"
    BUSINESS_UNIT = "business_unit"
    PRODUCT = "product"
    CUSTOMER_SEGMENT = "customer_segment"
    EVENT = "event"
    PERSON = "person"
    DOCUMENT = "document"


class RelationType(Enum):
    """Types of relationships between entities."""
    CAUSES = "causes"
    AFFECTS = "affects"
    CORRELATES_WITH = "correlates_with"
    PART_OF = "part_of"
    OCCURRED_DURING = "occurred_during"
    BELONGS_TO = "belongs_to"
    SIMILAR_TO = "similar_to"
    CONTRADICTS = "contradicts"
    SUPPORTS = "supports"
    DERIVED_FROM = "derived_from"
    MEASURED_BY = "measured_by"


@dataclass
class Entity:
    """An entity in the knowledge graph."""
    id: str
    name: str
    entity_type: EntityType
    properties: Dict[str, Any] = field(default_factory=dict)
    embedding: Optional[List[float]] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: Optional[str] = None


@dataclass
class Relationship:
    """A relationship between entities."""
    id: str
    source_id: str
    target_id: str
    relation_type: RelationType
    weight: float = 1.0
    properties: Dict[str, Any] = field(default_factory=dict)
    evidence: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class KnowledgeGraph:
    """A knowledge graph with entities and relationships."""
    entities: Dict[str, Entity] = field(default_factory=dict)
    relationships: Dict[str, Relationship] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def add_entity(self, entity: Entity):
        """Add an entity to the graph."""
        self.entities[entity.id] = entity
    
    def add_relationship(self, relationship: Relationship):
        """Add a relationship to the graph."""
        self.relationships[relationship.id] = relationship
    
    def get_entity(self, entity_id: str) -> Optional[Entity]:
        """Get an entity by ID."""
        return self.entities.get(entity_id)
    
    def get_relationships_for(self, entity_id: str) -> List[Relationship]:
        """Get all relationships involving an entity."""
        return [
            r for r in self.relationships.values()
            if r.source_id == entity_id or r.target_id == entity_id
        ]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'entities': {
                k: {
                    'id': v.id,
                    'name': v.name,
                    'type': v.entity_type.value,
                    'properties': v.properties
                }
                for k, v in self.entities.items()
            },
            'relationships': {
                k: {
                    'id': v.id,
                    'source': v.source_id,
                    'target': v.target_id,
                    'type': v.relation_type.value,
                    'weight': v.weight
                }
                for k, v in self.relationships.items()
            },
            'metadata': self.metadata
        }
    
    def to_visualization_data(self) -> Dict[str, Any]:
        """Convert to format suitable for visualization (D3.js, vis.js, etc.)."""
        nodes = []
        links = []
        
        for entity in self.entities.values():
            nodes.append({
                'id': entity.id,
                'label': entity.name,
                'group': entity.entity_type.value,
                'properties': entity.properties
            })
        
        for rel in self.relationships.values():
            links.append({
                'source': rel.source_id,
                'target': rel.target_id,
                'label': rel.relation_type.value,
                'weight': rel.weight
            })
        
        return {'nodes': nodes, 'links': links}


class GrafitiAgent:
    """
    Grafiti Knowledge Graph Agent.
    
    Provides graph-based knowledge management capabilities:
    - Entity extraction from analysis results
    - Relationship mapping and inference
    - Temporal knowledge tracking
    - Context-aware retrieval for analysis
    
    Usage:
        agent = GrafitiAgent()
        graph = await agent.build_graph_from_rca(rca_results)
        context = await agent.retrieve_context("revenue decline")
    """
    
    def __init__(
        self,
        endpoint: Optional[str] = None,
        api_key: Optional[str] = None,
        embedding_model: str = "text-embedding-ada-002",
        enable_persistence: bool = True,
        storage_path: Optional[str] = None
    ):
        """
        Initialize the Grafiti Agent.
        
        Args:
            endpoint: Grafiti service endpoint
            api_key: API key for Grafiti
            embedding_model: Model for generating embeddings
            enable_persistence: Enable graph persistence
            storage_path: Path for local storage
        """
        self.endpoint = endpoint or os.getenv("GRAFITI_ENDPOINT")
        self.api_key = api_key or os.getenv("GRAFITI_API_KEY")
        self.embedding_model = embedding_model
        self.enable_persistence = enable_persistence
        self.storage_path = storage_path or ".grafiti_cache"
        
        # In-memory graph store
        self._graphs: Dict[str, KnowledgeGraph] = {}
        self._global_graph = KnowledgeGraph(metadata={'name': 'global', 'created': datetime.now().isoformat()})
        
        # Callbacks
        self._progress_callback: Optional[Callable[[str, float], None]] = None
        
        logger.info(f"GrafitiAgent initialized, persistence={'enabled' if enable_persistence else 'disabled'}")
    
    def set_progress_callback(self, callback: Callable[[str, float], None]):
        """Set callback for progress updates."""
        self._progress_callback = callback
    
    def _report_progress(self, message: str, progress: float):
        """Report progress to callback."""
        if self._progress_callback:
            self._progress_callback(message, progress)
    
    def _generate_id(self, *args) -> str:
        """Generate a unique ID from components."""
        content = ":".join(str(a) for a in args)
        return hashlib.md5(content.encode()).hexdigest()[:12]
    
    async def build_graph_from_rca(
        self,
        rca_results: Dict[str, Any],
        investigation_id: Optional[str] = None
    ) -> KnowledgeGraph:
        """
        Build a knowledge graph from RCA results.
        
        Args:
            rca_results: Results from RCA analysis
            investigation_id: Optional ID for the investigation
            
        Returns:
            KnowledgeGraph with extracted entities and relationships
        """
        logger.info("Building knowledge graph from RCA results...")
        self._report_progress("Extracting entities...", 0.1)
        
        graph = KnowledgeGraph(metadata={
            'investigation_id': investigation_id or self._generate_id(datetime.now().isoformat()),
            'created': datetime.now().isoformat(),
            'source': 'rca_analysis'
        })
        
        try:
            # Extract question/metric entity
            if 'question' in rca_results:
                question_entity = Entity(
                    id=self._generate_id('question', rca_results['question']),
                    name=rca_results['question'][:100],
                    entity_type=EntityType.METRIC,
                    properties={'full_text': rca_results['question']}
                )
                graph.add_entity(question_entity)
                self._global_graph.add_entity(question_entity)
            
            # Extract root causes
            self._report_progress("Processing root causes...", 0.3)
            root_causes = rca_results.get('root_causes', [])
            for i, rc in enumerate(root_causes):
                rc_entity = Entity(
                    id=self._generate_id('root_cause', i, rc.get('description', '')),
                    name=rc.get('description', f'Root Cause {i+1}')[:100],
                    entity_type=EntityType.ROOT_CAUSE,
                    properties={
                        'rank': rc.get('rank', i + 1),
                        'impact': rc.get('impact', 0),
                        'impact_pct': rc.get('impact_pct', 0),
                        'confidence': rc.get('confidence', 'Medium'),
                        'dimension': rc.get('dimension'),
                        'dimension_value': rc.get('dimension_value')
                    }
                )
                graph.add_entity(rc_entity)
                self._global_graph.add_entity(rc_entity)
                
                # Add dimension entity if present
                if rc.get('dimension'):
                    dim_entity = Entity(
                        id=self._generate_id('dimension', rc['dimension']),
                        name=rc['dimension'],
                        entity_type=EntityType.DIMENSION
                    )
                    graph.add_entity(dim_entity)
                    self._global_graph.add_entity(dim_entity)
                    
                    # Relationship: dimension affects root cause
                    rel = Relationship(
                        id=self._generate_id('rel', dim_entity.id, rc_entity.id),
                        source_id=dim_entity.id,
                        target_id=rc_entity.id,
                        relation_type=RelationType.AFFECTS,
                        weight=rc.get('impact_pct', 0) / 100 if rc.get('impact_pct') else 0.5
                    )
                    graph.add_relationship(rel)
                    self._global_graph.add_relationship(rel)
                
                # Relationship: root cause affects metric
                if 'question' in rca_results:
                    rel = Relationship(
                        id=self._generate_id('rel', rc_entity.id, question_entity.id),
                        source_id=rc_entity.id,
                        target_id=question_entity.id,
                        relation_type=RelationType.CAUSES,
                        weight=rc.get('impact_pct', 50) / 100,
                        evidence=rc.get('evidence', [])
                    )
                    graph.add_relationship(rel)
                    self._global_graph.add_relationship(rel)
            
            # Extract recommendations
            self._report_progress("Processing recommendations...", 0.6)
            recommendations = rca_results.get('recommendations', [])
            for i, rec in enumerate(recommendations):
                rec_text = rec if isinstance(rec, str) else rec.get('text', str(rec))
                rec_entity = Entity(
                    id=self._generate_id('recommendation', i, rec_text),
                    name=rec_text[:100],
                    entity_type=EntityType.RECOMMENDATION,
                    properties={'full_text': rec_text, 'priority': i + 1}
                )
                graph.add_entity(rec_entity)
                self._global_graph.add_entity(rec_entity)
                
                # Link recommendations to root causes
                for rc_id in [e.id for e in graph.entities.values() if e.entity_type == EntityType.ROOT_CAUSE]:
                    rel = Relationship(
                        id=self._generate_id('rel', rec_entity.id, rc_id),
                        source_id=rec_entity.id,
                        target_id=rc_id,
                        relation_type=RelationType.DERIVED_FROM,
                        weight=0.8
                    )
                    graph.add_relationship(rel)
            
            # Store graph
            self._report_progress("Storing graph...", 0.9)
            self._graphs[graph.metadata['investigation_id']] = graph
            
            self._report_progress("Graph complete!", 1.0)
            logger.info(f"Knowledge graph built: {len(graph.entities)} entities, {len(graph.relationships)} relationships")
            
            return graph
            
        except Exception as e:
            logger.error(f"Error building graph: {e}")
            return graph
    
    async def extract_entities(
        self,
        text: str,
        entity_types: Optional[List[EntityType]] = None
    ) -> List[Entity]:
        """
        Extract entities from text.
        
        Args:
            text: Text to extract entities from
            entity_types: Filter for specific entity types
            
        Returns:
            List of extracted entities
        """
        # In production, use NER models or LLM
        # For now, simple keyword extraction
        entities = []
        
        # Simple pattern matching for demonstration
        keywords = {
            EntityType.METRIC: ['revenue', 'sales', 'conversion', 'churn', 'retention', 'growth'],
            EntityType.DIMENSION: ['region', 'country', 'product', 'channel', 'segment', 'category'],
            EntityType.TIME_PERIOD: ['month', 'quarter', 'year', 'week', 'day']
        }
        
        text_lower = text.lower()
        
        for entity_type, words in keywords.items():
            if entity_types and entity_type not in entity_types:
                continue
            
            for word in words:
                if word in text_lower:
                    entities.append(Entity(
                        id=self._generate_id('entity', word),
                        name=word.title(),
                        entity_type=entity_type
                    ))
        
        return entities
    
    async def find_related_entities(
        self,
        entity_id: str,
        relation_types: Optional[List[RelationType]] = None,
        max_depth: int = 2
    ) -> List[Tuple[Entity, Relationship]]:
        """
        Find entities related to a given entity.
        
        Args:
            entity_id: Source entity ID
            relation_types: Filter for specific relationship types
            max_depth: Maximum relationship depth to traverse
            
        Returns:
            List of (entity, relationship) tuples
        """
        related = []
        visited = set()
        
        def traverse(current_id: str, depth: int):
            if depth > max_depth or current_id in visited:
                return
            
            visited.add(current_id)
            
            for rel in self._global_graph.get_relationships_for(current_id):
                if relation_types and rel.relation_type not in relation_types:
                    continue
                
                other_id = rel.target_id if rel.source_id == current_id else rel.source_id
                other_entity = self._global_graph.get_entity(other_id)
                
                if other_entity:
                    related.append((other_entity, rel))
                    traverse(other_id, depth + 1)
        
        traverse(entity_id, 0)
        return related
    
    async def retrieve_context(
        self,
        query: str,
        max_results: int = 10
    ) -> Dict[str, Any]:
        """
        Retrieve relevant context from the knowledge graph.
        
        Args:
            query: Query text
            max_results: Maximum results to return
            
        Returns:
            Context dictionary with relevant entities and relationships
        """
        logger.info(f"Retrieving context for: {query[:50]}...")
        
        # Extract entities from query
        query_entities = await self.extract_entities(query)
        
        # Find related entities
        relevant_entities = []
        relevant_relationships = []
        
        for qe in query_entities:
            # Find similar entities in graph
            for entity in self._global_graph.entities.values():
                if (entity.entity_type == qe.entity_type or 
                    qe.name.lower() in entity.name.lower()):
                    relevant_entities.append(entity)
                    
                    # Get relationships
                    for rel in self._global_graph.get_relationships_for(entity.id):
                        relevant_relationships.append(rel)
        
        # Deduplicate and limit
        seen_ids = set()
        unique_entities = []
        for e in relevant_entities:
            if e.id not in seen_ids:
                seen_ids.add(e.id)
                unique_entities.append(e)
        
        return {
            'query': query,
            'entities': [
                {'id': e.id, 'name': e.name, 'type': e.entity_type.value}
                for e in unique_entities[:max_results]
            ],
            'relationships': [
                {
                    'source': r.source_id,
                    'target': r.target_id,
                    'type': r.relation_type.value,
                    'weight': r.weight
                }
                for r in relevant_relationships[:max_results * 2]
            ],
            'graph_summary': {
                'total_entities': len(self._global_graph.entities),
                'total_relationships': len(self._global_graph.relationships)
            }
        }
    
    async def merge_graphs(
        self,
        graph_ids: List[str]
    ) -> KnowledgeGraph:
        """
        Merge multiple knowledge graphs.
        
        Args:
            graph_ids: List of graph IDs to merge
            
        Returns:
            Merged KnowledgeGraph
        """
        merged = KnowledgeGraph(metadata={
            'merged_from': graph_ids,
            'created': datetime.now().isoformat()
        })
        
        for gid in graph_ids:
            if gid in self._graphs:
                graph = self._graphs[gid]
                for entity in graph.entities.values():
                    merged.add_entity(entity)
                for rel in graph.relationships.values():
                    merged.add_relationship(rel)
        
        return merged
    
    def get_visualization_data(
        self,
        graph_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get visualization data for a graph.
        
        Args:
            graph_id: Specific graph ID or None for global graph
            
        Returns:
            Visualization-ready data
        """
        graph = self._graphs.get(graph_id, self._global_graph) if graph_id else self._global_graph
        return graph.to_visualization_data()
    
    def get_graph_summary(self) -> Dict[str, Any]:
        """Get summary of all graphs."""
        return {
            'global': {
                'entities': len(self._global_graph.entities),
                'relationships': len(self._global_graph.relationships)
            },
            'investigations': {
                gid: {
                    'entities': len(g.entities),
                    'relationships': len(g.relationships)
                }
                for gid, g in self._graphs.items()
            }
        }
    
    def export_graph(
        self,
        graph_id: Optional[str] = None,
        format: str = "json"
    ) -> str:
        """
        Export graph to string format.
        
        Args:
            graph_id: Specific graph ID or None for global
            format: Export format (json, cypher, gml)
            
        Returns:
            Exported graph string
        """
        graph = self._graphs.get(graph_id, self._global_graph) if graph_id else self._global_graph
        
        if format == "json":
            return json.dumps(graph.to_dict(), indent=2)
        elif format == "cypher":
            # Generate Cypher statements for Neo4j
            statements = []
            for entity in graph.entities.values():
                props = json.dumps(entity.properties)
                statements.append(f"CREATE (:{entity.entity_type.value} {{id: '{entity.id}', name: '{entity.name}', properties: {props}}})")
            for rel in graph.relationships.values():
                statements.append(f"MATCH (a {{id: '{rel.source_id}'}}), (b {{id: '{rel.target_id}'}}) CREATE (a)-[:{rel.relation_type.value} {{weight: {rel.weight}}}]->(b)")
            return "\n".join(statements)
        else:
            return json.dumps(graph.to_dict())


# Convenience function
async def quick_graph_build(rca_results: Dict[str, Any]) -> KnowledgeGraph:
    """Quick helper to build graph from RCA results."""
    agent = GrafitiAgent()
    return await agent.build_graph_from_rca(rca_results)
