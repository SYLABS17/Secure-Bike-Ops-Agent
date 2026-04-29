"""
Schema Registry
Loads and manages data schema definitions for RCA analysis
"""

import yaml
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class Measure:
    """Definition of a measure/metric."""
    name: str
    description: str
    aggregation: str
    expression: Optional[str] = None


@dataclass
class Attribute:
    """Definition of a dimension attribute."""
    name: str
    description: str


@dataclass
class ForeignKey:
    """Definition of a foreign key relationship."""
    column: str
    references: str


@dataclass
class HierarchyLevel:
    """Definition of a hierarchy level."""
    level: str
    column: str


@dataclass
class FactTable:
    """Definition of a fact table."""
    name: str
    description: str
    primary_key: str
    measures: List[Measure]
    time_dimension: Optional[str] = None
    foreign_keys: List[ForeignKey] = field(default_factory=list)
    status_column: Optional[str] = None
    status_values: Dict[int, str] = field(default_factory=dict)


@dataclass
class DimensionTable:
    """Definition of a dimension table."""
    name: str
    description: str
    primary_key: str
    attributes: List[Attribute]
    foreign_keys: List[ForeignKey] = field(default_factory=list)
    hierarchy: List[HierarchyLevel] = field(default_factory=list)


@dataclass
class AnalysisDimension:
    """Definition of an analysis dimension."""
    name: str
    expression: Optional[str] = None
    table: Optional[str] = None
    column: Optional[str] = None
    join_path: Optional[List[str]] = None


@dataclass
class BusinessMetric:
    """Definition of a business metric."""
    name: str
    description: str
    sql: str
    table: str
    trend_expectation: str
    join: Optional[str] = None


@dataclass
class RCAScenario:
    """Definition of an RCA scenario."""
    name: str
    description: str
    primary_metric: str
    drill_dimensions: List[str]
    hypotheses: List[str]


@dataclass
class JoinPath:
    """Definition of a join path."""
    name: str
    description: str
    path: List[Dict[str, str]]


class SchemaRegistry:
    """
    Registry for data schema definitions.
    Loads schema from YAML and provides access to table/metric definitions.
    """
    
    def __init__(self, schema_path: Optional[str] = None):
        """
        Initialize schema registry.
        
        Args:
            schema_path: Path to schema YAML file. If None, uses default location.
        """
        if schema_path is None:
            # Default to config/schema.yaml relative to project root
            schema_path = Path(__file__).parent.parent.parent / "config" / "schema.yaml"
        
        self.schema_path = Path(schema_path)
        self._schema: Dict[str, Any] = {}
        self._fact_tables: Dict[str, FactTable] = {}
        self._dimension_tables: Dict[str, DimensionTable] = {}
        self._analysis_dimensions: Dict[str, List[AnalysisDimension]] = {}
        self._business_metrics: Dict[str, BusinessMetric] = {}
        self._rca_scenarios: Dict[str, RCAScenario] = {}
        self._join_paths: Dict[str, JoinPath] = {}
        
        self.table_prefix = "adventureworks_"
        
        self._load_schema()
    
    def _load_schema(self):
        """Load schema from YAML file."""
        if not self.schema_path.exists():
            logger.warning(f"Schema file not found: {self.schema_path}")
            return
        
        with open(self.schema_path, 'r') as f:
            self._schema = yaml.safe_load(f)
        
        # Extract table prefix
        if 'database' in self._schema:
            self.table_prefix = self._schema['database'].get('table_prefix', 'adventureworks_')
        
        # Parse fact tables
        self._parse_fact_tables()
        
        # Parse dimension tables
        self._parse_dimension_tables()
        
        # Parse analysis dimensions
        self._parse_analysis_dimensions()
        
        # Parse business metrics
        self._parse_business_metrics()
        
        # Parse RCA scenarios
        self._parse_rca_scenarios()
        
        # Parse join paths
        self._parse_join_paths()
        
        logger.info(f"Loaded schema with {len(self._fact_tables)} fact tables, "
                   f"{len(self._dimension_tables)} dimension tables, "
                   f"{len(self._business_metrics)} metrics")
    
    def _parse_fact_tables(self):
        """Parse fact table definitions."""
        for name, definition in self._schema.get('fact_tables', {}).items():
            measures = [
                Measure(
                    name=m['name'],
                    description=m['description'],
                    aggregation=m['aggregation'],
                    expression=m.get('expression')
                )
                for m in definition.get('measures', [])
            ]
            
            foreign_keys = [
                ForeignKey(column=fk['column'], references=fk['references'])
                for fk in definition.get('foreign_keys', [])
            ]
            
            self._fact_tables[name] = FactTable(
                name=name,
                description=definition['description'],
                primary_key=definition['primary_key'],
                measures=measures,
                time_dimension=definition.get('time_dimension'),
                foreign_keys=foreign_keys,
                status_column=definition.get('status_column'),
                status_values=definition.get('status_values', {})
            )
    
    def _parse_dimension_tables(self):
        """Parse dimension table definitions."""
        for name, definition in self._schema.get('dimension_tables', {}).items():
            attributes = [
                Attribute(name=a['name'], description=a['description'])
                for a in definition.get('attributes', [])
            ]
            
            foreign_keys = [
                ForeignKey(column=fk['column'], references=fk['references'])
                for fk in definition.get('foreign_keys', [])
            ]
            
            hierarchy = [
                HierarchyLevel(level=h['level'], column=h['column'])
                for h in definition.get('hierarchy', [])
            ]
            
            self._dimension_tables[name] = DimensionTable(
                name=name,
                description=definition['description'],
                primary_key=definition['primary_key'],
                attributes=attributes,
                foreign_keys=foreign_keys,
                hierarchy=hierarchy
            )
    
    def _parse_analysis_dimensions(self):
        """Parse analysis dimension definitions."""
        for category, dimensions in self._schema.get('analysis_dimensions', {}).items():
            self._analysis_dimensions[category] = [
                AnalysisDimension(
                    name=d['name'],
                    expression=d.get('expression'),
                    table=d.get('table'),
                    column=d.get('column'),
                    join_path=d.get('join_path')
                )
                for d in dimensions
            ]
    
    def _parse_business_metrics(self):
        """Parse business metric definitions."""
        for key, definition in self._schema.get('business_metrics', {}).items():
            self._business_metrics[key] = BusinessMetric(
                name=definition['name'],
                description=definition['description'],
                sql=definition['sql'],
                table=definition['table'],
                trend_expectation=definition['trend_expectation'],
                join=definition.get('join')
            )
    
    def _parse_rca_scenarios(self):
        """Parse RCA scenario definitions."""
        for key, definition in self._schema.get('rca_scenarios', {}).items():
            self._rca_scenarios[key] = RCAScenario(
                name=definition['name'],
                description=definition['description'],
                primary_metric=definition['primary_metric'],
                drill_dimensions=definition['drill_dimensions'],
                hypotheses=definition['hypotheses']
            )
    
    def _parse_join_paths(self):
        """Parse join path definitions."""
        for key, definition in self._schema.get('join_paths', {}).items():
            self._join_paths[key] = JoinPath(
                name=key,
                description=definition['description'],
                path=definition['path']
            )
    
    def get_fact_table(self, name: str) -> Optional[FactTable]:
        """Get fact table definition by name."""
        return self._fact_tables.get(name)
    
    def get_dimension_table(self, name: str) -> Optional[DimensionTable]:
        """Get dimension table definition by name."""
        return self._dimension_tables.get(name)
    
    def get_table(self, name: str) -> Optional[FactTable | DimensionTable]:
        """Get any table definition by name."""
        return self._fact_tables.get(name) or self._dimension_tables.get(name)
    
    def get_metric(self, key: str) -> Optional[BusinessMetric]:
        """Get business metric definition by key."""
        return self._business_metrics.get(key)
    
    def get_scenario(self, key: str) -> Optional[RCAScenario]:
        """Get RCA scenario definition by key."""
        return self._rca_scenarios.get(key)
    
    def get_analysis_dimensions(self, category: str) -> List[AnalysisDimension]:
        """Get analysis dimensions for a category."""
        return self._analysis_dimensions.get(category, [])
    
    def get_all_analysis_dimensions(self) -> List[AnalysisDimension]:
        """Get all analysis dimensions across all categories."""
        all_dims = []
        for dims in self._analysis_dimensions.values():
            all_dims.extend(dims)
        return all_dims
    
    def get_join_path(self, key: str) -> Optional[JoinPath]:
        """Get join path definition by key."""
        return self._join_paths.get(key)
    
    def get_full_table_name(self, table: str) -> str:
        """Get full table name with prefix."""
        if table.startswith(self.table_prefix):
            return table
        return f"{self.table_prefix}{table}"
    
    def list_fact_tables(self) -> List[str]:
        """List all fact table names."""
        return list(self._fact_tables.keys())
    
    def list_dimension_tables(self) -> List[str]:
        """List all dimension table names."""
        return list(self._dimension_tables.keys())
    
    def list_metrics(self) -> List[str]:
        """List all metric keys."""
        return list(self._business_metrics.keys())
    
    def list_scenarios(self) -> List[str]:
        """List all scenario keys."""
        return list(self._rca_scenarios.keys())
    
    def get_schema_summary(self) -> Dict[str, Any]:
        """Get summary of schema for agent context."""
        return {
            "fact_tables": {
                name: {
                    "description": ft.description,
                    "measures": [m.name for m in ft.measures],
                    "time_dimension": ft.time_dimension
                }
                for name, ft in self._fact_tables.items()
            },
            "dimension_tables": {
                name: {
                    "description": dt.description,
                    "attributes": [a.name for a in dt.attributes]
                }
                for name, dt in self._dimension_tables.items()
            },
            "business_metrics": {
                key: {
                    "name": m.name,
                    "description": m.description
                }
                for key, m in self._business_metrics.items()
            },
            "rca_scenarios": {
                key: {
                    "name": s.name,
                    "description": s.description,
                    "dimensions": s.drill_dimensions
                }
                for key, s in self._rca_scenarios.items()
            }
        }
    
    def generate_join_sql(
        self,
        from_table: str,
        to_table: str,
        alias_from: Optional[str] = None,
        alias_to: Optional[str] = None
    ) -> Optional[str]:
        """
        Generate JOIN SQL between two tables.
        
        Args:
            from_table: Source table name
            to_table: Target table name
            alias_from: Alias for source table
            alias_to: Alias for target table
            
        Returns:
            JOIN SQL clause or None if no relationship found
        """
        # Check for direct relationship via foreign keys
        from_def = self.get_table(from_table)
        if from_def is None:
            return None
        
        for fk in from_def.foreign_keys:
            ref_table, ref_column = fk.references.split('.')
            if ref_table == to_table:
                from_alias = alias_from or from_table
                to_alias = alias_to or to_table
                return (f"INNER JOIN {self.get_full_table_name(to_table)} {to_alias} "
                       f"ON {from_alias}.{fk.column} = {to_alias}.{ref_column}")
        
        return None
