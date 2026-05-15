"""Read-only MCP server for the Microsoft Fabric OLAP layer.

Exposes Fabric Lakehouse SQL analytics endpoints (one per business-unit
lakehouse) and the curated gold Warehouse over the Microsoft Fabric private
link. All queries are guarded SELECT-only and scoped to the tables that the
Fabric ETL notebooks publish for that domain.

Connection model:

* `FABRIC_SQL_ENDPOINT` is the per-workspace SQL endpoint hostname returned by
  Fabric (for example, ``<workspace-id>.datawarehouse.fabric.microsoft.com``).
* Each Lakehouse and the Warehouse are addressed as separate logical databases
  on that endpoint.
* Authentication uses the AKS pod's user-assigned managed identity through
  ``ActiveDirectoryMsi``.  The identity must be added as a Fabric workspace
  member with at least Viewer role and as a SQL user on each Lakehouse /
  Warehouse SQL endpoint.
"""

from __future__ import annotations

import os
import re
from typing import Any

from src.data.bike_ops_metadata import BIKE_OPS_DOMAINS
from src.data.fabric_metadata import (
    FABRIC_GOLD_WAREHOUSE_NAME,
    FABRIC_LAKEHOUSES,
    FABRIC_WORKSPACE_NAME,
    GOLD_WAREHOUSE_TABLES,
    fabric_summary,
    lakehouse_for,
)

try:
    from mcp.server.fastmcp import FastMCP
except ImportError:  # pragma: no cover - surfaced by main() when the server is run
    FastMCP = None  # type: ignore[assignment]


FORBIDDEN_SQL = re.compile(
    r"\b(insert|update|delete|merge|drop|alter|create|truncate|execute|exec|grant|revoke|backup|restore)\b",
    re.IGNORECASE,
)


def _connection_string(database: str) -> str:
    endpoint = os.getenv("FABRIC_SQL_ENDPOINT", "")
    if not endpoint:
        raise RuntimeError("FABRIC_SQL_ENDPOINT must be set to the Fabric workspace SQL endpoint hostname.")

    if not endpoint.startswith("tcp:"):
        endpoint = f"tcp:{endpoint},1433" if "," not in endpoint else f"tcp:{endpoint}"

    base = (
        "Driver={ODBC Driver 18 for SQL Server};"
        f"Server={endpoint};"
        f"Database={database};"
        "Encrypt=yes;"
        "TrustServerCertificate=no;"
        "Connection Timeout=30;"
    )
    client_id = os.getenv("AZURE_CLIENT_ID", "")
    user_assigned = f"UID={client_id};" if client_id else ""
    return f"{base}Authentication=ActiveDirectoryMsi;{user_assigned}"


def _connect(database: str):
    import pyodbc

    return pyodbc.connect(_connection_string(database))


def _guard_read_only(sql: str, allowed_tables: set[str] | None) -> str:
    normalized = sql.strip().rstrip(";").strip()
    if not normalized.lower().startswith("select"):
        raise ValueError("Only SELECT statements are allowed through the Fabric SQL MCP server.")
    if FORBIDDEN_SQL.search(normalized):
        raise ValueError("Write, DDL, permission, and procedure commands are blocked.")
    if ";" in normalized:
        raise ValueError("Only one SELECT statement is allowed per MCP call.")
    if allowed_tables is not None:
        referenced = {
            match.group(1).split(".")[-1].strip("[]\"").lower()
            for match in re.finditer(r"\b(?:from|join)\s+([\[\]\w.\"]+)", normalized, flags=re.IGNORECASE)
        }
        disallowed = sorted(table for table in referenced if table not in allowed_tables)
        if disallowed:
            raise ValueError(
                f"Query references table(s) outside the Fabric allowlist: {', '.join(disallowed)}"
            )
    return normalized


def _fetch(sql: str, database: str, max_rows: int) -> dict[str, Any]:
    capped = max(1, min(max_rows, 500))
    with _connect(database) as connection:
        cursor = connection.cursor()
        cursor.execute(sql)
        columns = [column[0] for column in cursor.description or []]
        rows = cursor.fetchmany(capped)
    return {
        "workspace": FABRIC_WORKSPACE_NAME,
        "database": database,
        "row_count": len(rows),
        "max_rows": capped,
        "columns": columns,
        "rows": [dict(zip(columns, row)) for row in rows],
    }


if FastMCP is not None:
    mcp = FastMCP("bike-ops-fabric-mcp")

    @mcp.tool()
    def fabric_overview() -> dict[str, Any]:
        """Return the Fabric workspace, lakehouses, and gold warehouse layout."""
        return fabric_summary()

    @mcp.tool()
    def list_lakehouses() -> dict[str, Any]:
        """List Fabric lakehouses, one per business-unit domain."""
        return {
            "workspace": FABRIC_WORKSPACE_NAME,
            "lakehouses": [
                {
                    "domain": lh.domain_key,
                    "display_name": BIKE_OPS_DOMAINS[lh.domain_key].display_name,
                    "lakehouse_name": lh.lakehouse_name,
                    "sql_endpoint_database": lh.sql_endpoint_database,
                    "bronze_tables": list(lh.bronze_tables),
                    "silver_tables": list(lh.silver_tables),
                }
                for lh in FABRIC_LAKEHOUSES.values()
            ],
        }

    @mcp.tool()
    def query_lakehouse(domain: str, sql: str, max_rows: int = 100) -> dict[str, Any]:
        """Run a read-only SELECT against a domain Lakehouse SQL endpoint (silver layer preferred)."""
        lh = lakehouse_for(domain)
        allowed = {*lh.bronze_tables, *lh.silver_tables}
        guarded = _guard_read_only(sql, allowed_tables=allowed)
        return _fetch(guarded, lh.sql_endpoint_database, max_rows=max_rows)

    @mcp.tool()
    def query_warehouse(sql: str, max_rows: int = 100) -> dict[str, Any]:
        """Run a read-only SELECT against the curated gold Warehouse."""
        guarded = _guard_read_only(sql, allowed_tables=set(GOLD_WAREHOUSE_TABLES))
        return _fetch(guarded, FABRIC_GOLD_WAREHOUSE_NAME, max_rows=max_rows)

else:
    mcp = None


def main() -> None:
    if mcp is None:
        raise RuntimeError("Install the 'mcp' package before running the Fabric MCP server.")

    transport = os.getenv("MCP_TRANSPORT", "stdio")
    mcp.run(transport=transport)


if __name__ == "__main__":
    main()
