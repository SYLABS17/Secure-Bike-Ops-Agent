"""
Azure Databricks SQL Connector.
Handles connections to a Databricks SQL warehouse.
"""

import logging
import os
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

import pandas as pd
from databricks import sql

logger = logging.getLogger(__name__)


class DatabricksConnector:
    """Connector for Azure Databricks SQL warehouses."""

    def __init__(
        self,
        server_hostname: Optional[str] = None,
        http_path: Optional[str] = None,
        access_token: Optional[str] = None,
        catalog: Optional[str] = None,
        schema: Optional[str] = None,
        connection_timeout: int = 30,
        query_timeout: int = 300,
        table_prefix: str = "adventureworks_",
        **_: Any,
    ):
        self.server_hostname = server_hostname or os.getenv("DATABRICKS_SERVER_HOSTNAME", "")
        self.http_path = http_path or os.getenv("DATABRICKS_HTTP_PATH", "")
        self.access_token = access_token or os.getenv("DATABRICKS_TOKEN", "")
        self.catalog = catalog or os.getenv("DATABRICKS_CATALOG")
        self.schema = schema or os.getenv("DATABRICKS_SCHEMA")
        self.connection_timeout = connection_timeout
        self.query_timeout = query_timeout
        self.table_prefix = table_prefix
        self._connection = None

    def _validate_config(self) -> None:
        missing = [
            name
            for name, value in {
                "DATABRICKS_SERVER_HOSTNAME": self.server_hostname,
                "DATABRICKS_HTTP_PATH": self.http_path,
                "DATABRICKS_TOKEN": self.access_token,
            }.items()
            if not value
        ]
        if missing:
            raise ValueError(f"Missing Databricks SQL configuration: {', '.join(missing)}")

    def connect(self):
        """Establish a connection to Databricks SQL."""
        if self._connection is not None:
            try:
                with self._connection.cursor() as cursor:
                    cursor.execute("SELECT 1")
                return self._connection
            except Exception:
                self._connection = None

        self._validate_config()
        logger.info("Connecting to Databricks SQL warehouse: %s", self.server_hostname)
        self._connection = sql.connect(
            server_hostname=self.server_hostname.replace("https://", "").rstrip("/"),
            http_path=self.http_path,
            access_token=self.access_token,
            catalog=self.catalog,
            schema=self.schema,
        )
        logger.info("Successfully connected to Databricks SQL warehouse")
        return self._connection

    def disconnect(self) -> None:
        """Close the database connection."""
        if self._connection is not None:
            try:
                self._connection.close()
                logger.info("Disconnected from Databricks SQL warehouse")
            except Exception as exc:
                logger.warning("Error closing Databricks connection: %s", exc)
            finally:
                self._connection = None

    @contextmanager
    def get_connection(self):
        conn = self.connect()
        yield conn

    def execute_query(
        self,
        query: str,
        params: Optional[tuple] = None,
        return_dataframe: bool = True,
    ) -> pd.DataFrame | List[Dict[str, Any]]:
        """Execute a Databricks SQL query and return results."""
        query_to_run = query.strip().rstrip(";")
        logger.debug("Executing Databricks query: %s", query_to_run[:200])

        with self.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(query_to_run, params or None)
                columns = [column[0] for column in cursor.description] if cursor.description else []
                rows = cursor.fetchall()

        results = [dict(zip(columns, row)) for row in rows]
        if return_dataframe:
            return pd.DataFrame(results)
        return results

    def get_table_name(self, base_name: str) -> str:
        table = f"{self.table_prefix}{base_name.lower()}"
        if self.catalog and self.schema:
            return f"{self.catalog}.{self.schema}.{table}"
        if self.schema:
            return f"{self.schema}.{table}"
        return table

    def get_table_schema(self, table_name: str) -> pd.DataFrame:
        return self.execute_query(f"DESCRIBE TABLE {self.get_table_name(table_name)}")

    def get_table_sample(self, table_name: str, n_rows: int = 5) -> pd.DataFrame:
        return self.execute_query(f"SELECT * FROM {self.get_table_name(table_name)} LIMIT {n_rows}")

    def get_table_stats(self, table_name: str) -> Dict[str, Any]:
        full_table_name = self.get_table_name(table_name)
        count_result = self.execute_query(f"SELECT COUNT(*) AS row_count FROM {full_table_name}")
        schema = self.get_table_schema(table_name)
        return {
            "table_name": full_table_name,
            "row_count": int(count_result.iloc[0]["row_count"]),
            "column_count": len(schema),
            "columns": schema.iloc[:, 0].tolist() if not schema.empty else [],
        }

    def list_tables(self) -> List[str]:
        result = self.execute_query(f"SHOW TABLES LIKE '{self.table_prefix}*'")
        if result.empty:
            return []
        name_column = "tableName" if "tableName" in result.columns else result.columns[-1]
        return result[name_column].tolist()

    def test_connection(self) -> bool:
        try:
            result = self.execute_query("SELECT 1 AS test")
            return not result.empty and int(result.iloc[0]["test"]) == 1
        except Exception as exc:
            logger.error("Databricks connection test failed: %s", exc)
            return False


class DatabricksConnectorPool:
    """Simple connection pool for Databricks SQL connections."""

    def __init__(self, connector_config: Dict[str, Any], pool_size: int = 5):
        self.connector_config = connector_config
        self.pool_size = pool_size
        self._pool: List[DatabricksConnector] = []
        self._available: List[DatabricksConnector] = []

    def _create_connector(self) -> DatabricksConnector:
        return DatabricksConnector(**self.connector_config)

    def acquire(self) -> DatabricksConnector:
        if self._available:
            return self._available.pop()
        if len(self._pool) < self.pool_size:
            connector = self._create_connector()
            self._pool.append(connector)
            return connector
        raise RuntimeError("Connection pool exhausted")

    def release(self, connector: DatabricksConnector) -> None:
        if connector in self._pool:
            self._available.append(connector)

    def close_all(self) -> None:
        for connector in self._pool:
            connector.disconnect()
        self._pool.clear()
        self._available.clear()

    @contextmanager
    def connection(self):
        connector = self.acquire()
        try:
            yield connector
        finally:
            self.release(connector)
