"""Seed synthetic bike operations data into Azure SQL databases."""

from __future__ import annotations

import argparse
import os
import re
from pathlib import Path


DEFAULT_DATABASES = {
    "MasterDb": "bikeops_master",
    "PartsDb": "bikeops_parts",
    "ProductionDb": "bikeops_production",
    "LogisticsDb": "bikeops_logistics",
    "SalesDb": "bikeops_sales",
}

SCRIPT_PLAN = [
    ("00_create_databases.sql", "master"),
    ("10_master.sql", "MasterDb"),
    ("20_parts.sql", "PartsDb"),
    ("30_production.sql", "ProductionDb"),
    ("40_logistics.sql", "LogisticsDb"),
    ("50_sales.sql", "SalesDb"),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed synthetic bike operations data into Azure SQL.")
    parser.add_argument("--server", default=os.getenv("BIKE_OPS_SQL_SERVER", ""))
    parser.add_argument("--auth-mode", default=os.getenv("BIKE_OPS_SQL_AUTH_MODE", "sql"), choices=["sql", "managed_identity"])
    parser.add_argument("--user", default=os.getenv("BIKE_OPS_SQL_USER", os.getenv("BIKE_OPS_SQL_ADMIN_USER", "")))
    parser.add_argument("--password", default=os.getenv("BIKE_OPS_SQL_PASSWORD", os.getenv("BIKE_OPS_SQL_ADMIN_PASSWORD", "")))
    parser.add_argument("--sql-dir", default=str(Path(__file__).resolve().parents[1] / "data" / "sql" / "bike_ops"))
    for variable, default in DEFAULT_DATABASES.items():
        parser.add_argument(f"--{variable}", default=os.getenv(variable.upper(), default))
    return parser.parse_args()


def connection_string(args: argparse.Namespace, database: str) -> str:
    if not args.server:
        raise ValueError("--server or BIKE_OPS_SQL_SERVER is required")

    server = args.server
    if not server.startswith("tcp:"):
        server = f"tcp:{server},1433" if "," not in server else f"tcp:{server}"

    base = (
        "Driver={ODBC Driver 18 for SQL Server};"
        f"Server={server};"
        f"Database={database};"
        "Encrypt=yes;"
        "TrustServerCertificate=no;"
        "Connection Timeout=30;"
    )

    if args.auth_mode == "managed_identity":
        client_id = os.getenv("AZURE_CLIENT_ID", "")
        user_assigned = f"UID={client_id};" if client_id else ""
        return f"{base}Authentication=ActiveDirectoryMsi;{user_assigned}"

    if not args.user or not args.password:
        raise ValueError("--user and --password are required for SQL authentication")
    return f"{base}UID={args.user};PWD={args.password};"


def render_sql(text: str, variables: dict[str, str]) -> str:
    rendered = text
    for key, value in variables.items():
        rendered = rendered.replace(f"$({key})", value)
    return rendered


def split_batches(sql_text: str) -> list[str]:
    return [batch.strip() for batch in re.split(r"^\s*GO\s*$", sql_text, flags=re.IGNORECASE | re.MULTILINE) if batch.strip()]


def execute_script(args: argparse.Namespace, sql_path: Path, database: str, variables: dict[str, str]) -> None:
    import pyodbc

    sql_text = render_sql(sql_path.read_text(encoding="utf-8"), variables)
    batches = split_batches(sql_text)
    print(f"Seeding {database} from {sql_path.name} ({len(batches)} batches)")
    with pyodbc.connect(connection_string(args, database), autocommit=True) as connection:
        cursor = connection.cursor()
        for batch in batches:
            cursor.execute(batch)


def main() -> None:
    args = parse_args()
    sql_dir = Path(args.sql_dir)
    variables = {key: getattr(args, key) for key in DEFAULT_DATABASES}

    for script_name, database_key in SCRIPT_PLAN:
        database = database_key if database_key == "master" else variables[database_key]
        execute_script(args, sql_dir / script_name, database, variables)

    print("Synthetic bike operations seed completed.")


if __name__ == "__main__":
    main()