"""
SQL Query Builder for RCA Analysis
Generates optimized SQL queries for dimensional analysis
"""

from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
import re


class AggregationType(Enum):
    """Supported aggregation types."""
    SUM = "SUM"
    AVG = "AVG"
    COUNT = "COUNT"
    COUNT_DISTINCT = "COUNT_DISTINCT"
    MIN = "MIN"
    MAX = "MAX"
    STDDEV = "STDDEV"
    VARIANCE = "VARIANCE"


class DatePart(Enum):
    """Date parts for time-based analysis."""
    YEAR = "YEAR"
    QUARTER = "QUARTER"
    MONTH = "MONTH"
    WEEK = "WEEK"
    DAY = "DAY"
    DAYOFWEEK = "DAYOFWEEK"


@dataclass
class Metric:
    """Definition of a metric to calculate."""
    name: str
    expression: str
    aggregation: AggregationType = AggregationType.SUM
    alias: Optional[str] = None
    
    def to_sql(self) -> str:
        """Generate SQL expression for this metric."""
        if self.aggregation == AggregationType.COUNT_DISTINCT:
            sql = f"COUNT(DISTINCT {self.expression})"
        else:
            sql = f"{self.aggregation.value}({self.expression})"
        
        alias = self.alias or self.name
        return f"{sql} AS [{alias}]"


@dataclass
class Dimension:
    """Definition of a dimension for grouping."""
    name: str
    expression: str
    alias: Optional[str] = None
    
    def to_sql(self) -> str:
        """Generate SQL expression for this dimension."""
        alias = self.alias or self.name
        if self.expression == alias:
            return f"[{self.expression}]"
        return f"{self.expression} AS [{alias}]"
    
    def group_by_sql(self) -> str:
        """Generate GROUP BY clause for this dimension."""
        return self.expression


@dataclass
class DateFilter:
    """Date range filter."""
    column: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    
    def to_sql(self) -> str:
        """Generate WHERE clause for date filter."""
        conditions = []
        if self.start_date:
            conditions.append(f"{self.column} >= '{self.start_date}'")
        if self.end_date:
            conditions.append(f"{self.column} <= '{self.end_date}'")
        return " AND ".join(conditions) if conditions else "1=1"


@dataclass
class Join:
    """Table join definition."""
    table: str
    alias: Optional[str] = None
    on_clause: str = ""
    join_type: str = "INNER"
    
    def to_sql(self) -> str:
        """Generate JOIN clause."""
        alias_clause = f" {self.alias}" if self.alias else ""
        return f"{self.join_type} JOIN {self.table}{alias_clause} ON {self.on_clause}"


@dataclass
class QueryBuilder:
    """
    SQL Query Builder for RCA analysis.
    Constructs complex analytical queries with proper joins and aggregations.
    """
    
    table_prefix: str = "adventureworks_"
    base_table: str = ""
    base_alias: str = ""
    
    # Query components
    metrics: List[Metric] = field(default_factory=list)
    dimensions: List[Dimension] = field(default_factory=list)
    joins: List[Join] = field(default_factory=list)
    where_conditions: List[str] = field(default_factory=list)
    having_conditions: List[str] = field(default_factory=list)
    order_by: List[str] = field(default_factory=list)
    limit: Optional[int] = None
    
    def _get_table_name(self, table: str) -> str:
        """Get full table name with prefix."""
        if table.startswith(self.table_prefix):
            return table
        return f"{self.table_prefix}{table.lower()}"
    
    def from_table(self, table: str, alias: Optional[str] = None) -> 'QueryBuilder':
        """Set the base table."""
        self.base_table = self._get_table_name(table)
        self.base_alias = alias or ""
        return self
    
    def add_metric(
        self,
        name: str,
        expression: str,
        aggregation: AggregationType = AggregationType.SUM,
        alias: Optional[str] = None
    ) -> 'QueryBuilder':
        """Add a metric to calculate."""
        self.metrics.append(Metric(name, expression, aggregation, alias))
        return self
    
    def add_dimension(
        self,
        name: str,
        expression: Optional[str] = None,
        alias: Optional[str] = None
    ) -> 'QueryBuilder':
        """Add a dimension for grouping."""
        expr = expression or name
        self.dimensions.append(Dimension(name, expr, alias))
        return self
    
    def add_time_dimension(
        self,
        date_column: str,
        date_part: DatePart,
        alias: Optional[str] = None
    ) -> 'QueryBuilder':
        """Add a time-based dimension."""
        if date_part == DatePart.QUARTER:
            expression = f"CONCAT('Q', DATEPART(QUARTER, {date_column}))"
        elif date_part == DatePart.DAYOFWEEK:
            expression = f"DATENAME(WEEKDAY, {date_column})"
        else:
            expression = f"{date_part.value}({date_column})"
        
        dim_alias = alias or f"{date_part.value.lower()}"
        self.dimensions.append(Dimension(date_part.value, expression, dim_alias))
        return self
    
    def join(
        self,
        table: str,
        on_clause: str,
        alias: Optional[str] = None,
        join_type: str = "INNER"
    ) -> 'QueryBuilder':
        """Add a table join."""
        full_table = self._get_table_name(table)
        self.joins.append(Join(full_table, alias, on_clause, join_type))
        return self
    
    def where(self, condition: str) -> 'QueryBuilder':
        """Add a WHERE condition."""
        self.where_conditions.append(condition)
        return self
    
    def where_date_range(
        self,
        column: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> 'QueryBuilder':
        """Add date range filter."""
        date_filter = DateFilter(column, start_date, end_date)
        condition = date_filter.to_sql()
        if condition != "1=1":
            self.where_conditions.append(condition)
        return self
    
    def having(self, condition: str) -> 'QueryBuilder':
        """Add a HAVING condition."""
        self.having_conditions.append(condition)
        return self
    
    def order(self, column: str, direction: str = "DESC") -> 'QueryBuilder':
        """Add ORDER BY clause."""
        self.order_by.append(f"{column} {direction}")
        return self
    
    def top(self, n: int) -> 'QueryBuilder':
        """Limit results."""
        self.limit = n
        return self
    
    def build(self) -> str:
        """Build the final SQL query."""
        parts = []
        
        # SELECT clause
        select_items = []
        for dim in self.dimensions:
            select_items.append(dim.to_sql())
        for metric in self.metrics:
            select_items.append(metric.to_sql())
        
        limit_clause = f"TOP {self.limit} " if self.limit else ""
        parts.append(f"SELECT {limit_clause}{', '.join(select_items)}")
        
        # FROM clause
        alias_clause = f" {self.base_alias}" if self.base_alias else ""
        parts.append(f"FROM {self.base_table}{alias_clause}")
        
        # JOIN clauses
        for join in self.joins:
            parts.append(join.to_sql())
        
        # WHERE clause
        if self.where_conditions:
            parts.append(f"WHERE {' AND '.join(self.where_conditions)}")
        
        # GROUP BY clause
        if self.dimensions:
            group_by_items = [dim.group_by_sql() for dim in self.dimensions]
            parts.append(f"GROUP BY {', '.join(group_by_items)}")
        
        # HAVING clause
        if self.having_conditions:
            parts.append(f"HAVING {' AND '.join(self.having_conditions)}")
        
        # ORDER BY clause
        if self.order_by:
            parts.append(f"ORDER BY {', '.join(self.order_by)}")
        
        return "\n".join(parts)
    
    def reset(self) -> 'QueryBuilder':
        """Reset all query components."""
        self.base_table = ""
        self.base_alias = ""
        self.metrics = []
        self.dimensions = []
        self.joins = []
        self.where_conditions = []
        self.having_conditions = []
        self.order_by = []
        self.limit = None
        return self


class RCAQueryTemplates:
    """
    Pre-built query templates for common RCA scenarios.
    """
    
    def __init__(self, table_prefix: str = "adventureworks_"):
        self.table_prefix = table_prefix
        
    def _t(self, table: str) -> str:
        """Get table name with prefix."""
        return f"{self.table_prefix}{table}"
    
    def revenue_by_dimension(
        self,
        dimension_column: str,
        dimension_table: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        join_clause: Optional[str] = None
    ) -> str:
        """Generate revenue breakdown by a dimension."""
        
        base_query = f"""
        SELECT 
            {dimension_column} AS dimension_value,
            SUM(soh.TotalDue) AS revenue,
            COUNT(DISTINCT soh.SalesOrderID) AS order_count,
            AVG(soh.TotalDue) AS avg_order_value
        FROM {self._t('salesorderheader')} soh
        """
        
        if dimension_table and join_clause:
            base_query += f"\n        {join_clause}"
        
        conditions = []
        if start_date:
            conditions.append(f"soh.OrderDate >= '{start_date}'")
        if end_date:
            conditions.append(f"soh.OrderDate <= '{end_date}'")
        
        if conditions:
            base_query += f"\n        WHERE {' AND '.join(conditions)}"
        
        base_query += f"""
        GROUP BY {dimension_column}
        ORDER BY revenue DESC
        """
        
        return base_query
    
    def period_comparison(
        self,
        metric_expression: str,
        metric_alias: str,
        baseline_start: str,
        baseline_end: str,
        comparison_start: str,
        comparison_end: str,
        dimension_column: Optional[str] = None
    ) -> str:
        """Generate period-over-period comparison query."""
        
        dimension_select = f"{dimension_column}," if dimension_column else ""
        dimension_group = f"{dimension_column}," if dimension_column else ""
        
        return f"""
        WITH baseline AS (
            SELECT 
                {dimension_select}
                {metric_expression} AS baseline_value
            FROM {self._t('salesorderheader')} soh
            WHERE soh.OrderDate >= '{baseline_start}' AND soh.OrderDate <= '{baseline_end}'
            {'GROUP BY ' + dimension_group if dimension_column else ''}
        ),
        comparison AS (
            SELECT 
                {dimension_select}
                {metric_expression} AS comparison_value
            FROM {self._t('salesorderheader')} soh
            WHERE soh.OrderDate >= '{comparison_start}' AND soh.OrderDate <= '{comparison_end}'
            {'GROUP BY ' + dimension_group if dimension_column else ''}
        )
        SELECT 
            {'b.' + dimension_column + ',' if dimension_column else ''}
            b.baseline_value,
            c.comparison_value,
            c.comparison_value - b.baseline_value AS absolute_change,
            CASE 
                WHEN b.baseline_value = 0 THEN NULL
                ELSE (c.comparison_value - b.baseline_value) * 100.0 / b.baseline_value
            END AS percent_change
        FROM baseline b
        {'FULL OUTER JOIN comparison c ON b.' + dimension_column + ' = c.' + dimension_column if dimension_column else 'CROSS JOIN comparison c'}
        ORDER BY absolute_change
        """
    
    def contribution_analysis(
        self,
        dimension_column: str,
        metric_expression: str,
        baseline_start: str,
        baseline_end: str,
        comparison_start: str,
        comparison_end: str,
        dimension_table: Optional[str] = None,
        join_clause: Optional[str] = None
    ) -> str:
        """Generate contribution analysis query showing each dimension's share of total change."""
        
        join_sql = f"\n        {join_clause}" if join_clause else ""
        
        return f"""
        WITH baseline AS (
            SELECT 
                {dimension_column} AS dimension_value,
                {metric_expression} AS metric_value
            FROM {self._t('salesorderheader')} soh{join_sql}
            WHERE soh.OrderDate >= '{baseline_start}' AND soh.OrderDate <= '{baseline_end}'
            GROUP BY {dimension_column}
        ),
        comparison AS (
            SELECT 
                {dimension_column} AS dimension_value,
                {metric_expression} AS metric_value
            FROM {self._t('salesorderheader')} soh{join_sql}
            WHERE soh.OrderDate >= '{comparison_start}' AND soh.OrderDate <= '{comparison_end}'
            GROUP BY {dimension_column}
        ),
        totals AS (
            SELECT 
                SUM(b.metric_value) AS total_baseline,
                SUM(c.metric_value) AS total_comparison,
                SUM(c.metric_value) - SUM(b.metric_value) AS total_change
            FROM baseline b
            FULL OUTER JOIN comparison c ON b.dimension_value = c.dimension_value
        )
        SELECT 
            COALESCE(b.dimension_value, c.dimension_value) AS dimension_value,
            COALESCE(b.metric_value, 0) AS baseline_value,
            COALESCE(c.metric_value, 0) AS comparison_value,
            COALESCE(c.metric_value, 0) - COALESCE(b.metric_value, 0) AS absolute_change,
            CASE 
                WHEN t.total_change = 0 THEN 0
                ELSE (COALESCE(c.metric_value, 0) - COALESCE(b.metric_value, 0)) * 100.0 / ABS(t.total_change)
            END AS contribution_pct,
            SUM(COALESCE(c.metric_value, 0) - COALESCE(b.metric_value, 0)) OVER (
                ORDER BY COALESCE(c.metric_value, 0) - COALESCE(b.metric_value, 0)
                ROWS UNBOUNDED PRECEDING
            ) * 100.0 / NULLIF(t.total_change, 0) AS cumulative_contribution_pct
        FROM baseline b
        FULL OUTER JOIN comparison c ON b.dimension_value = c.dimension_value
        CROSS JOIN totals t
        ORDER BY absolute_change
        """
    
    def pareto_analysis(
        self,
        dimension_column: str,
        metric_expression: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> str:
        """Generate Pareto analysis query."""
        
        date_filter = ""
        if start_date and end_date:
            date_filter = f"WHERE soh.OrderDate >= '{start_date}' AND soh.OrderDate <= '{end_date}'"
        elif start_date:
            date_filter = f"WHERE soh.OrderDate >= '{start_date}'"
        elif end_date:
            date_filter = f"WHERE soh.OrderDate <= '{end_date}'"
        
        return f"""
        WITH ranked AS (
            SELECT 
                {dimension_column} AS dimension_value,
                {metric_expression} AS metric_value,
                ROW_NUMBER() OVER (ORDER BY {metric_expression} DESC) AS rank
            FROM {self._t('salesorderheader')} soh
            {date_filter}
            GROUP BY {dimension_column}
        ),
        totals AS (
            SELECT SUM(metric_value) AS total_value FROM ranked
        )
        SELECT 
            r.dimension_value,
            r.metric_value,
            r.rank,
            r.metric_value * 100.0 / t.total_value AS pct_of_total,
            SUM(r.metric_value) OVER (ORDER BY r.rank ROWS UNBOUNDED PRECEDING) * 100.0 / t.total_value AS cumulative_pct
        FROM ranked r
        CROSS JOIN totals t
        ORDER BY r.rank
        """
    
    def time_series(
        self,
        metric_expression: str,
        metric_alias: str,
        date_granularity: str = "MONTH",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> str:
        """Generate time series query for trend analysis."""
        
        if date_granularity.upper() == "MONTH":
            date_group = "YEAR(soh.OrderDate), MONTH(soh.OrderDate)"
            date_select = "DATEFROMPARTS(YEAR(soh.OrderDate), MONTH(soh.OrderDate), 1) AS period_start"
        elif date_granularity.upper() == "QUARTER":
            date_group = "YEAR(soh.OrderDate), DATEPART(QUARTER, soh.OrderDate)"
            date_select = "DATEFROMPARTS(YEAR(soh.OrderDate), (DATEPART(QUARTER, soh.OrderDate)-1)*3+1, 1) AS period_start"
        elif date_granularity.upper() == "WEEK":
            date_group = "YEAR(soh.OrderDate), DATEPART(WEEK, soh.OrderDate)"
            date_select = "DATEADD(WEEK, DATEPART(WEEK, soh.OrderDate)-1, DATEFROMPARTS(YEAR(soh.OrderDate), 1, 1)) AS period_start"
        else:  # DAY
            date_group = "CAST(soh.OrderDate AS DATE)"
            date_select = "CAST(soh.OrderDate AS DATE) AS period_start"
        
        date_filter = ""
        conditions = []
        if start_date:
            conditions.append(f"soh.OrderDate >= '{start_date}'")
        if end_date:
            conditions.append(f"soh.OrderDate <= '{end_date}'")
        if conditions:
            date_filter = f"WHERE {' AND '.join(conditions)}"
        
        return f"""
        SELECT 
            {date_select},
            {metric_expression} AS {metric_alias}
        FROM {self._t('salesorderheader')} soh
        {date_filter}
        GROUP BY {date_group}
        ORDER BY period_start
        """


def sanitize_identifier(identifier: str) -> str:
    """Sanitize a SQL identifier to prevent injection."""
    # Remove any characters that aren't alphanumeric or underscore
    sanitized = re.sub(r'[^\w]', '', identifier)
    # Ensure it doesn't start with a number
    if sanitized and sanitized[0].isdigit():
        sanitized = f"col_{sanitized}"
    return sanitized
