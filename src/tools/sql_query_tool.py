"""
SQL Query Tool for RCA Agent
Executes queries against Microsoft Fabric SQL endpoint
"""

import json
import os
import struct
import logging
from typing import Optional

import pandas as pd
import pyodbc
from azure.identity import DefaultAzureCredential, ClientSecretCredential
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)


def _get_fabric_connection():
    """Create connection to Fabric SQL endpoint."""
    sql_endpoint = os.getenv("FABRIC_SQL_ENDPOINT")
    database = os.getenv("FABRIC_DATABASE_NAME")
    tenant_id = os.getenv("FABRIC_TENANT_ID")
    client_id = os.getenv("FABRIC_CLIENT_ID")
    client_secret = os.getenv("FABRIC_CLIENT_SECRET")
    
    # Get credential
    if client_id and client_secret:
        credential = ClientSecretCredential(tenant_id, client_id, client_secret)
    else:
        credential = DefaultAzureCredential()
    
    # Get token
    token = credential.get_token("https://database.windows.net/.default")
    token_bytes = token.token.encode("utf-16-le")
    token_struct = struct.pack(f'<I{len(token_bytes)}s', len(token_bytes), token_bytes)
    
    # Connect
    conn_str = (
        f"DRIVER={{ODBC Driver 18 for SQL Server}};"
        f"SERVER={sql_endpoint};"
        f"DATABASE={database};"
        f"Encrypt=yes;TrustServerCertificate=no;"
    )
    
    return pyodbc.connect(conn_str, attrs_before={1256: token_struct})


def execute_sql_query(query: str, max_rows: int = 1000) -> str:
    """
    Execute a SQL query against the Fabric SQL endpoint and return results.
    
    Use this tool to query the AdventureWorks database tables. Available tables include:
    - adventureworks_salesorderheader: Sales transactions with TotalDue, OrderDate, CustomerID, TerritoryID
    - adventureworks_salesorderdetail: Order line items with ProductID, OrderQty, UnitPrice, LineTotal
    - adventureworks_product: Products with Name, Color, Size, ListPrice, StandardCost
    - adventureworks_productcategory: Categories (Bikes, Components, Clothing, Accessories)
    - adventureworks_productsubcategory: Subcategories linked to categories
    - adventureworks_customer: Customer information
    - adventureworks_salesterritory: Sales regions with Name, CountryRegionCode, Group
    
    Args:
        query: SQL query to execute. Use standard T-SQL syntax.
        max_rows: Maximum rows to return (default 1000)
        
    Returns:
        JSON string with query results including data, columns, and summary statistics
    """
    logger.info(f"Executing SQL query: {query[:200]}...")
    
    try:
        conn = _get_fabric_connection()
        
        # Add TOP clause if not present to prevent huge result sets
        query_upper = query.upper()
        if "TOP" not in query_upper and "LIMIT" not in query_upper:
            if "SELECT" in query_upper:
                query = query.replace("SELECT ", f"SELECT TOP {max_rows} ", 1)
                query = query.replace("select ", f"SELECT TOP {max_rows} ", 1)
        
        df = pd.read_sql(query, conn)
        conn.close()
        
        # Build result
        result = {
            "success": True,
            "row_count": len(df),
            "columns": list(df.columns),
            "data": df.head(100).to_dict(orient="records"),  # Limit for token efficiency
        }
        
        # Add summary for large results
        if len(df) > 100:
            result["note"] = f"Showing first 100 of {len(df)} rows"
        
        # Add basic stats for numeric columns
        numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
        if numeric_cols:
            stats = {}
            for col in numeric_cols[:5]:  # Limit to first 5 numeric columns
                stats[col] = {
                    "sum": float(df[col].sum()),
                    "mean": float(df[col].mean()),
                    "min": float(df[col].min()),
                    "max": float(df[col].max())
                }
            result["numeric_summary"] = stats
        
        logger.info(f"Query returned {len(df)} rows")
        return json.dumps(result, default=str)
        
    except pyodbc.Error as e:
        logger.error(f"SQL error: {e}")
        return json.dumps({
            "success": False,
            "error": f"SQL Error: {str(e)}",
            "query": query
        })
    except Exception as e:
        logger.error(f"Query execution failed: {e}")
        return json.dumps({
            "success": False,
            "error": str(e),
            "query": query
        })


def get_table_schema(table_name: str) -> str:
    """
    Get the schema (column definitions) for a specific table.
    
    Use this to understand what columns are available in a table before querying.
    
    Args:
        table_name: Name of the table (e.g., 'salesorderheader', 'product')
                   Can include or exclude the 'adventureworks_' prefix.
        
    Returns:
        JSON string with column names, data types, and nullable flags
    """
    prefix = os.getenv("FABRIC_TABLE_PREFIX", "adventureworks_")
    
    # Normalize table name
    if not table_name.lower().startswith(prefix.lower()):
        full_name = f"{prefix}{table_name.lower()}"
    else:
        full_name = table_name.lower()
    
    query = f"""
    SELECT 
        COLUMN_NAME as column_name,
        DATA_TYPE as data_type,
        IS_NULLABLE as is_nullable,
        CHARACTER_MAXIMUM_LENGTH as max_length
    FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_NAME = '{full_name}'
    ORDER BY ORDINAL_POSITION
    """
    
    return execute_sql_query(query)


def list_available_tables() -> str:
    """
    List all AdventureWorks tables available in the database.
    
    Use this to discover what tables you can query.
    
    Returns:
        JSON string with list of table names
    """
    prefix = os.getenv("FABRIC_TABLE_PREFIX", "adventureworks_")
    
    query = f"""
    SELECT 
        TABLE_NAME as table_name,
        TABLE_TYPE as table_type
    FROM INFORMATION_SCHEMA.TABLES
    WHERE TABLE_NAME LIKE '{prefix}%'
    ORDER BY TABLE_NAME
    """
    
    return execute_sql_query(query)


def get_date_range() -> str:
    """
    Get the date range of available sales data.
    
    Use this to understand what time periods can be analyzed.
    
    Returns:
        JSON with min_date, max_date, and total_orders
    """
    prefix = os.getenv("FABRIC_TABLE_PREFIX", "adventureworks_")
    
    query = f"""
    SELECT 
        MIN(OrderDate) as min_date,
        MAX(OrderDate) as max_date,
        COUNT(*) as total_orders
    FROM {prefix}salesorderheader
    """
    
    return execute_sql_query(query)


def get_dimension_values(dimension: str) -> str:
    """
    Get distinct values for a dimension to understand available categories.
    
    Args:
        dimension: One of 'territory', 'category', 'subcategory', 'product', 'status'
        
    Returns:
        JSON with distinct values and counts
    """
    prefix = os.getenv("FABRIC_TABLE_PREFIX", "adventureworks_")
    
    dimension_queries = {
        "territory": f"""
            SELECT 
                st.Name as dimension_value,
                st.[Group] as region_group,
                COUNT(DISTINCT soh.SalesOrderID) as order_count,
                SUM(soh.TotalDue) as total_revenue
            FROM {prefix}salesorderheader soh
            JOIN {prefix}salesterritory st ON soh.TerritoryID = st.TerritoryID
            GROUP BY st.Name, st.[Group]
            ORDER BY total_revenue DESC
        """,
        "category": f"""
            SELECT 
                pc.Name as dimension_value,
                COUNT(DISTINCT sod.SalesOrderID) as order_count,
                SUM(sod.LineTotal) as total_revenue
            FROM {prefix}salesorderdetail sod
            JOIN {prefix}product p ON sod.ProductID = p.ProductID
            JOIN {prefix}productsubcategory ps ON p.ProductSubcategoryID = ps.ProductSubcategoryID
            JOIN {prefix}productcategory pc ON ps.ProductCategoryID = pc.ProductCategoryID
            GROUP BY pc.Name
            ORDER BY total_revenue DESC
        """,
        "subcategory": f"""
            SELECT 
                ps.Name as dimension_value,
                pc.Name as category,
                COUNT(DISTINCT sod.SalesOrderID) as order_count,
                SUM(sod.LineTotal) as total_revenue
            FROM {prefix}salesorderdetail sod
            JOIN {prefix}product p ON sod.ProductID = p.ProductID
            JOIN {prefix}productsubcategory ps ON p.ProductSubcategoryID = ps.ProductSubcategoryID
            JOIN {prefix}productcategory pc ON ps.ProductCategoryID = pc.ProductCategoryID
            GROUP BY ps.Name, pc.Name
            ORDER BY total_revenue DESC
        """,
        "product": f"""
            SELECT TOP 50
                p.Name as dimension_value,
                ps.Name as subcategory,
                COUNT(DISTINCT sod.SalesOrderID) as order_count,
                SUM(sod.LineTotal) as total_revenue
            FROM {prefix}salesorderdetail sod
            JOIN {prefix}product p ON sod.ProductID = p.ProductID
            JOIN {prefix}productsubcategory ps ON p.ProductSubcategoryID = ps.ProductSubcategoryID
            GROUP BY p.Name, ps.Name
            ORDER BY total_revenue DESC
        """,
        "status": f"""
            SELECT 
                Status as dimension_value,
                CASE Status
                    WHEN 1 THEN 'In Process'
                    WHEN 2 THEN 'Approved'
                    WHEN 3 THEN 'Backordered'
                    WHEN 4 THEN 'Rejected'
                    WHEN 5 THEN 'Shipped'
                    WHEN 6 THEN 'Cancelled'
                    ELSE 'Unknown'
                END as status_name,
                COUNT(*) as order_count,
                SUM(TotalDue) as total_revenue
            FROM {prefix}salesorderheader
            GROUP BY Status
            ORDER BY order_count DESC
        """
    }
    
    if dimension.lower() not in dimension_queries:
        return json.dumps({
            "success": False,
            "error": f"Unknown dimension: {dimension}. Valid options: {list(dimension_queries.keys())}"
        })
    
    return execute_sql_query(dimension_queries[dimension.lower()])
