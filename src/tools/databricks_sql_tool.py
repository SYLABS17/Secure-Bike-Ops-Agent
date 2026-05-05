"""
Databricks SQL Integration Tool.
Provides tool functions for RCA agents to query Databricks SQL warehouses.
"""

import json
import logging
from typing import Any, Optional

from dotenv import load_dotenv

from src.tools.sql_query_tool import execute_sql_query, list_available_tables

load_dotenv()
logger = logging.getLogger(__name__)


def query_databricks_sql(
    question: str,
    context: Optional[Any] = None,
    additional_context: Optional[str] = None,
) -> str:
    """
    Query Databricks SQL for business data.

    This function accepts SQL directly. If a natural-language question is passed,
    the orchestrator should first translate it into approved Databricks SQL.
    """
    logger.info("Databricks SQL tool called: %s", question)

    text = question.strip()
    if not text.lower().startswith(("select", "with", "show", "describe")):
        return json.dumps({
            "success": False,
            "error": "Databricks SQL tool expects an approved SQL statement. Translate the business question to SQL before calling this tool.",
            "question": question,
            "additional_context": additional_context,
        })

    return execute_sql_query(text)


def list_databricks_sql_capabilities(context: Optional[Any] = None) -> str:
    """Return basic Databricks SQL tool capabilities and discoverable tables."""
    tables = list_available_tables()
    return json.dumps({
        "success": True,
        "capabilities": [
            "Execute approved read-only Databricks SQL statements",
            "List AdventureWorks Delta tables/views",
            "Return JSON rows and numeric summaries for RCA analysis",
        ],
        "tables": json.loads(tables),
    }, default=str)


def query_databricks_sql_fallback(question: str, context: Optional[Any] = None) -> str:
    """Answer common RCA questions with predefined Databricks SQL templates."""
    import os

    question_lower = question.lower()
    prefix = os.getenv("DATABRICKS_TABLE_PREFIX", "adventureworks_")

    if "territory" in question_lower and "revenue" in question_lower:
        query = f"""
        SELECT
            st.Name AS territory,
            st.`Group` AS region,
            SUM(soh.TotalDue) AS revenue,
            COUNT(DISTINCT soh.SalesOrderID) AS order_count
        FROM {prefix}salesorderheader soh
        JOIN {prefix}salesterritory st ON soh.TerritoryID = st.TerritoryID
        GROUP BY st.Name, st.`Group`
        ORDER BY revenue DESC
        """
    elif "product" in question_lower and "revenue" in question_lower:
        query = f"""
        SELECT
            p.Name AS product,
            pc.Name AS category,
            SUM(sod.LineTotal) AS revenue,
            SUM(sod.OrderQty) AS units_sold
        FROM {prefix}salesorderdetail sod
        JOIN {prefix}product p ON sod.ProductID = p.ProductID
        JOIN {prefix}productsubcategory ps ON p.ProductSubcategoryID = ps.ProductSubcategoryID
        JOIN {prefix}productcategory pc ON ps.ProductCategoryID = pc.ProductCategoryID
        GROUP BY p.Name, pc.Name
        ORDER BY revenue DESC
        LIMIT 20
        """
    elif "category" in question_lower:
        query = f"""
        SELECT
            pc.Name AS category,
            SUM(sod.LineTotal) AS revenue,
            COUNT(DISTINCT sod.SalesOrderID) AS order_count,
            AVG(sod.UnitPrice) AS avg_unit_price
        FROM {prefix}salesorderdetail sod
        JOIN {prefix}product p ON sod.ProductID = p.ProductID
        JOIN {prefix}productsubcategory ps ON p.ProductSubcategoryID = ps.ProductSubcategoryID
        JOIN {prefix}productcategory pc ON ps.ProductCategoryID = pc.ProductCategoryID
        GROUP BY pc.Name
        ORDER BY revenue DESC
        """
    else:
        query = f"""
        SELECT
            YEAR(OrderDate) AS year,
            MONTH(OrderDate) AS month,
            SUM(TotalDue) AS revenue,
            COUNT(DISTINCT SalesOrderID) AS order_count
        FROM {prefix}salesorderheader
        GROUP BY YEAR(OrderDate), MONTH(OrderDate)
        ORDER BY year, month
        """

    return execute_sql_query(query)
