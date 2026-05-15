"""Read-only SQL MCP server for the private bike operations databases."""

from __future__ import annotations

import os
import re
from typing import Any

from src.data.bike_ops_metadata import BIKE_OPS_DOMAINS, MASTER_DATABASE, BikeOpsDomain, database_names

try:
    from mcp.server.fastmcp import FastMCP
except ImportError:  # pragma: no cover - surfaced by main() when the server is run
    FastMCP = None  # type: ignore[assignment]


FORBIDDEN_SQL = re.compile(
    r"\b(insert|update|delete|merge|drop|alter|create|truncate|execute|exec|grant|revoke|backup|restore)\b",
    re.IGNORECASE,
)


def _domain(domain_key: str) -> BikeOpsDomain:
    try:
        return BIKE_OPS_DOMAINS[domain_key]
    except KeyError as exc:
        allowed = ", ".join(BIKE_OPS_DOMAINS)
        raise ValueError(f"Unknown domain '{domain_key}'. Allowed domains: {allowed}") from exc


def _database_for_domain(domain_key: str) -> str:
    if domain_key == "master":
        return MASTER_DATABASE
    return _domain(domain_key).database


def _connection_string(database: str) -> str:
    explicit = os.getenv("BIKE_OPS_SQL_CONNECTION_STRING")
    if explicit:
        if "Database=" in explicit or "Initial Catalog=" in explicit:
            return explicit
        return f"{explicit};Database={database}"

    server = os.getenv("BIKE_OPS_SQL_SERVER", "")
    if not server:
        raise RuntimeError("BIKE_OPS_SQL_SERVER must be set for the SQL MCP server.")

    if not server.startswith("tcp:"):
        server = f"tcp:{server},1433" if "," not in server else f"tcp:{server}"

    auth_mode = os.getenv("BIKE_OPS_SQL_AUTH_MODE", "managed_identity").lower()
    base = (
        "Driver={ODBC Driver 18 for SQL Server};"
        f"Server={server};"
        f"Database={database};"
        "Encrypt=yes;"
        "TrustServerCertificate=no;"
        "Connection Timeout=30;"
    )

    if auth_mode in {"managed_identity", "msi"}:
        client_id = os.getenv("AZURE_CLIENT_ID", "")
        user_assigned = f"UID={client_id};" if client_id else ""
        return f"{base}Authentication=ActiveDirectoryMsi;{user_assigned}"

    user = os.getenv("BIKE_OPS_SQL_USER", "")
    password = os.getenv("BIKE_OPS_SQL_PASSWORD", "")
    if not user or not password:
        raise RuntimeError("BIKE_OPS_SQL_USER and BIKE_OPS_SQL_PASSWORD are required for SQL auth mode.")
    return f"{base}UID={user};PWD={password};"


def _connect(database: str):
    import pyodbc

    return pyodbc.connect(_connection_string(database))


def _guard_read_only(sql: str, domain: BikeOpsDomain | None) -> str:
    normalized = sql.strip().rstrip(";").strip()
    if not normalized.lower().startswith("select"):
        raise ValueError("Only SELECT statements are allowed through the SQL MCP server.")
    if FORBIDDEN_SQL.search(normalized):
        raise ValueError("Write, DDL, permission, and procedure commands are blocked.")
    if ";" in normalized:
        raise ValueError("Only one SELECT statement is allowed per MCP call.")
    if domain:
        allowed_tables = {table.lower() for table in domain.owned_tables} | {"domain_kpi_snapshot"}
        referenced_tables = {
            match.group(1).split(".")[-1].strip("[]\"").lower()
            for match in re.finditer(r"\b(?:from|join)\s+([\[\]\w.\"]+)", normalized, flags=re.IGNORECASE)
        }
        disallowed = sorted(table for table in referenced_tables if table not in allowed_tables)
        if disallowed:
            raise ValueError(
                f"Query references table(s) outside the {domain.key} domain allowlist: {', '.join(disallowed)}"
            )
    return normalized


def _fetch(sql: str, database: str, max_rows: int) -> dict[str, Any]:
    capped_rows = max(1, min(max_rows, 500))
    with _connect(database) as connection:
        cursor = connection.cursor()
        cursor.execute(sql)
        columns = [column[0] for column in cursor.description or []]
        rows = cursor.fetchmany(capped_rows)
    return {
        "database": database,
        "row_count": len(rows),
        "max_rows": capped_rows,
        "columns": columns,
        "rows": [dict(zip(columns, row)) for row in rows],
    }


if FastMCP is not None:
    mcp = FastMCP("bike-ops-sql-mcp")

    @mcp.tool()
    def list_domains() -> dict[str, Any]:
        """List business domains, their databases, and allowed tables."""
        return {
            "databases": database_names(),
            "domains": [
                {
                    "key": domain.key,
                    "display_name": domain.display_name,
                    "owner": domain.owner,
                    "database": domain.database,
                    "allowed_tables": list(domain.owned_tables),
                    "primary_metrics": list(domain.primary_metrics),
                }
                for domain in BIKE_OPS_DOMAINS.values()
            ],
        }

    @mcp.tool()
    def describe_domain(domain: str) -> dict[str, Any]:
        """Describe one business domain and its SQL boundary."""
        domain_config = _domain(domain)
        return {
            "key": domain_config.key,
            "display_name": domain_config.display_name,
            "database": domain_config.database,
            "owner": domain_config.owner,
            "description": domain_config.description,
            "allowed_tables": list(domain_config.owned_tables),
            "primary_metrics": list(domain_config.primary_metrics),
        }

    @mcp.tool()
    def query_domain(domain: str, sql: str, max_rows: int = 100) -> dict[str, Any]:
        """Run a read-only SELECT against one domain database."""
        domain_config = _domain(domain)
        guarded_sql = _guard_read_only(sql, domain_config)
        return _fetch(guarded_sql, domain_config.database, max_rows=max_rows)

    @mcp.tool()
    def query_master(sql: str, max_rows: int = 100) -> dict[str, Any]:
        """Run a read-only SELECT against the central master operations database."""
        guarded_sql = _guard_read_only(sql, domain=None)
        return _fetch(guarded_sql, MASTER_DATABASE, max_rows=max_rows)

else:
    mcp = None


def main() -> None:
    if mcp is None:
        raise RuntimeError("Install the 'mcp' package before running the SQL MCP server.")

    transport = os.getenv("MCP_TRANSPORT", "stdio")
    mcp.run(transport=transport)


if __name__ == "__main__":
    main()