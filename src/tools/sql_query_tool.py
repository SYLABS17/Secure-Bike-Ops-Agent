"""
SQL Query Tool for RCA Agent.
Executes read-only queries against an Azure Databricks SQL warehouse.
"""

import json
import logging
import os
from typing import Any

import pandas as pd
from databricks import sql
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)


def _get_databricks_connection():
    """Create a connection to a Databricks SQL warehouse."""
    server_hostname = os.getenv("DATABRICKS_SERVER_HOSTNAME")
    http_path = os.getenv("DATABRICKS_HTTP_PATH")
    access_token = os.getenv("DATABRICKS_TOKEN")

    if not server_hostname or not http_path or not access_token:
        missing = [
            name
            for name, value in {
                "DATABRICKS_SERVER_HOSTNAME": server_hostname,
                "DATABRICKS_HTTP_PATH": http_path,
                "DATABRICKS_TOKEN": access_token,
            }.items()
            if not value
        ]
        raise ValueError(f"Missing Databricks SQL configuration: {', '.join(missing)}")

    return sql.connect(
        server_hostname=server_hostname.replace("https://", "").rstrip("/"),
        http_path=http_path,
        access_token=access_token,
    )


def _serialize_rows(rows: list[tuple[Any, ...]], columns: list[str]) -> list[dict[str, Any]]:
    return [dict(zip(columns, row)) for row in rows]


def _limit_query(query: str, max_rows: int) -> str:
    query_clean = query.strip().rstrip(";")
    if " limit " in f" {query_clean.lower()} ":
        return query_clean
    return f"{query_clean}\nLIMIT {max_rows}"


def execute_sql_query(query: str, max_rows: int = 1000) -> str:
    """
    Execute a SQL query against the Databricks SQL warehouse and return JSON.

    Use this tool to query the AdventureWorks Delta tables. The default table
    prefix is `adventureworks_`, and the SQL dialect is Databricks SQL.
    """
    logger.info("Executing Databricks SQL query: %s", query[:200])
    query_to_run = _limit_query(query, max_rows)

    try:
        with _get_databricks_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(query_to_run)
                columns = [column[0] for column in cursor.description] if cursor.description else []
                rows = cursor.fetchall()

        data = _serialize_rows(rows, columns)
        df = pd.DataFrame(data)
        result: dict[str, Any] = {
            "success": True,
            "row_count": len(data),
            "columns": columns,
            "data": data[:100],
        }

        if len(data) > 100:
            result["note"] = f"Showing first 100 of {len(data)} rows"

        numeric_cols = df.select_dtypes(include=["number"]).columns.tolist() if not df.empty else []
        if numeric_cols:
            result["numeric_summary"] = {
                col: {
                    "sum": float(df[col].sum()),
                    "mean": float(df[col].mean()),
                    "min": float(df[col].min()),
                    "max": float(df[col].max()),
                }
                for col in numeric_cols[:5]
            }

        logger.info("Databricks SQL query returned %s rows", len(data))
        return json.dumps(result, default=str)
    except Exception as exc:
        logger.error("Databricks SQL query failed: %s", exc)
        return json.dumps({"success": False, "error": str(exc), "query": query})


def _table_prefix() -> str:
    return os.getenv("DATABRICKS_TABLE_PREFIX", "adventureworks_")


def get_table_schema(table_name: str) -> str:
    """Get column definitions for an AdventureWorks Delta table or view."""
    prefix = _table_prefix()
    full_name = table_name.lower() if table_name.lower().startswith(prefix.lower()) else f"{prefix}{table_name.lower()}"

    query = f"DESCRIBE TABLE {full_name}"
    return execute_sql_query(query)


def list_available_tables() -> str:
    """List AdventureWorks tables available in the configured Databricks catalog/schema."""
    prefix = _table_prefix()
    query = f"""
    SHOW TABLES LIKE '{prefix}*'
    """
    return execute_sql_query(query)


def get_date_range() -> str:
    """Get the date range of available sales data."""
    prefix = _table_prefix()
    query = f"""
    SELECT
        MIN(OrderDate) AS min_date,
        MAX(OrderDate) AS max_date,
        COUNT(*) AS total_orders
    FROM {prefix}salesorderheader
    """
    return execute_sql_query(query)


def get_dimension_values(dimension: str) -> str:
    """Get distinct values for a supported RCA dimension."""
    prefix = _table_prefix()

    dimension_queries = {
        "territory": f"""
            SELECT
                st.Name AS dimension_value,
                st.`Group` AS region_group,
                COUNT(DISTINCT soh.SalesOrderID) AS order_count,
                SUM(soh.TotalDue) AS total_revenue
            FROM {prefix}salesorderheader soh
            JOIN {prefix}salesterritory st ON soh.TerritoryID = st.TerritoryID
            GROUP BY st.Name, st.`Group`
            ORDER BY total_revenue DESC
        """,
        "category": f"""
            SELECT
                pc.Name AS dimension_value,
                COUNT(DISTINCT sod.SalesOrderID) AS order_count,
                SUM(sod.LineTotal) AS total_revenue
            FROM {prefix}salesorderdetail sod
            JOIN {prefix}product p ON sod.ProductID = p.ProductID
            JOIN {prefix}productsubcategory ps ON p.ProductSubcategoryID = ps.ProductSubcategoryID
            JOIN {prefix}productcategory pc ON ps.ProductCategoryID = pc.ProductCategoryID
            GROUP BY pc.Name
            ORDER BY total_revenue DESC
        """,
        "subcategory": f"""
            SELECT
                ps.Name AS dimension_value,
                pc.Name AS category,
                COUNT(DISTINCT sod.SalesOrderID) AS order_count,
                SUM(sod.LineTotal) AS total_revenue
            FROM {prefix}salesorderdetail sod
            JOIN {prefix}product p ON sod.ProductID = p.ProductID
            JOIN {prefix}productsubcategory ps ON p.ProductSubcategoryID = ps.ProductSubcategoryID
            JOIN {prefix}productcategory pc ON ps.ProductCategoryID = pc.ProductCategoryID
            GROUP BY ps.Name, pc.Name
            ORDER BY total_revenue DESC
        """,
        "product": f"""
            SELECT
                p.Name AS dimension_value,
                ps.Name AS subcategory,
                COUNT(DISTINCT sod.SalesOrderID) AS order_count,
                SUM(sod.LineTotal) AS total_revenue
            FROM {prefix}salesorderdetail sod
            JOIN {prefix}product p ON sod.ProductID = p.ProductID
            JOIN {prefix}productsubcategory ps ON p.ProductSubcategoryID = ps.ProductSubcategoryID
            GROUP BY p.Name, ps.Name
            ORDER BY total_revenue DESC
            LIMIT 50
        """,
        "status": f"""
            SELECT
                Status AS dimension_value,
                CASE Status
                    WHEN 1 THEN 'In Process'
                    WHEN 2 THEN 'Approved'
                    WHEN 3 THEN 'Backordered'
                    WHEN 4 THEN 'Rejected'
                    WHEN 5 THEN 'Shipped'
                    WHEN 6 THEN 'Cancelled'
                    ELSE 'Unknown'
                END AS status_name,
                COUNT(*) AS order_count,
                SUM(TotalDue) AS total_revenue
            FROM {prefix}salesorderheader
            GROUP BY Status
            ORDER BY order_count DESC
        """,
    }

    if dimension.lower() not in dimension_queries:
        return json.dumps({
            "success": False,
            "error": f"Unknown dimension: {dimension}. Valid options: {list(dimension_queries.keys())}",
        })

    return execute_sql_query(dimension_queries[dimension.lower()])
