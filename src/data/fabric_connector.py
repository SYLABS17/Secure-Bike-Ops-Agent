"""
Microsoft Fabric SQL Connector
Handles connections to Fabric SQL Analytics endpoint with proper authentication
"""

import logging
from typing import Optional, Dict, Any, List
from contextlib import contextmanager
import struct

import pandas as pd
import pyodbc
from azure.identity import (
    DefaultAzureCredential,
    ClientSecretCredential,
    ManagedIdentityCredential
)

logger = logging.getLogger(__name__)


class FabricConnector:
    """
    Connector for Microsoft Fabric SQL Analytics Endpoint.
    
    Supports multiple authentication methods:
    - Managed Identity (recommended for production)
    - Service Principal
    - DefaultAzureCredential (development)
    """
    
    DRIVER = "{ODBC Driver 18 for SQL Server}"
    TOKEN_URL = "https://database.windows.net/.default"
    
    def __init__(
        self,
        sql_endpoint: str,
        database_name: str,
        tenant_id: str,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        use_managed_identity: bool = False,
        connection_timeout: int = 30,
        query_timeout: int = 300,
        table_prefix: str = "adventureworks_"
    ):
        """
        Initialize Fabric connector.
        
        Args:
            sql_endpoint: Fabric SQL Analytics endpoint URL
            database_name: Lakehouse or Warehouse database name
            tenant_id: Azure AD tenant ID
            client_id: Service Principal client ID (optional)
            client_secret: Service Principal client secret (optional)
            use_managed_identity: Use Managed Identity authentication
            connection_timeout: Connection timeout in seconds
            query_timeout: Query timeout in seconds
            table_prefix: Prefix for table names
        """
        self.sql_endpoint = sql_endpoint
        self.database_name = database_name
        self.tenant_id = tenant_id
        self.client_id = client_id
        self.client_secret = client_secret
        self.use_managed_identity = use_managed_identity
        self.connection_timeout = connection_timeout
        self.query_timeout = query_timeout
        self.table_prefix = table_prefix
        
        self._credential = self._create_credential()
        self._connection: Optional[pyodbc.Connection] = None
        
    def _create_credential(self):
        """Create Azure credential based on configuration."""
        if self.use_managed_identity:
            logger.info("Using Managed Identity for authentication")
            return ManagedIdentityCredential()
        elif self.client_id and self.client_secret:
            logger.info("Using Service Principal for authentication")
            return ClientSecretCredential(
                tenant_id=self.tenant_id,
                client_id=self.client_id,
                client_secret=self.client_secret
            )
        else:
            logger.info("Using DefaultAzureCredential for authentication")
            return DefaultAzureCredential()
    
    def _get_access_token(self) -> str:
        """Get Azure AD access token for SQL authentication."""
        token = self._credential.get_token(self.TOKEN_URL)
        return token.token
    
    def _create_token_struct(self, token: str) -> bytes:
        """
        Create token struct for pyodbc SQL Server authentication.
        This is required for Azure AD token-based auth with pyodbc.
        """
        token_bytes = token.encode("utf-16-le")
        token_struct = struct.pack(f'<I{len(token_bytes)}s', len(token_bytes), token_bytes)
        return token_struct
    
    def connect(self) -> pyodbc.Connection:
        """
        Establish connection to Fabric SQL endpoint.
        
        Returns:
            pyodbc.Connection: Active database connection
        """
        if self._connection is not None:
            try:
                # Test if connection is still alive
                self._connection.execute("SELECT 1")
                return self._connection
            except pyodbc.Error:
                self._connection = None
        
        logger.info(f"Connecting to Fabric SQL endpoint: {self.sql_endpoint}")
        
        # Get access token
        token = self._get_access_token()
        token_struct = self._create_token_struct(token)
        
        # Build connection string
        connection_string = (
            f"DRIVER={self.DRIVER};"
            f"SERVER={self.sql_endpoint};"
            f"DATABASE={self.database_name};"
            f"Encrypt=yes;"
            f"TrustServerCertificate=no;"
            f"Connection Timeout={self.connection_timeout};"
        )
        
        # Connect with token
        self._connection = pyodbc.connect(
            connection_string,
            attrs_before={
                # SQL_COPT_SS_ACCESS_TOKEN = 1256
                1256: token_struct
            }
        )
        
        logger.info("Successfully connected to Fabric SQL endpoint")
        return self._connection
    
    def disconnect(self):
        """Close the database connection."""
        if self._connection is not None:
            try:
                self._connection.close()
                logger.info("Disconnected from Fabric SQL endpoint")
            except pyodbc.Error as e:
                logger.warning(f"Error closing connection: {e}")
            finally:
                self._connection = None
    
    @contextmanager
    def get_connection(self):
        """
        Context manager for connection handling.
        
        Usage:
            with connector.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(query)
        """
        conn = self.connect()
        try:
            yield conn
        finally:
            # Don't disconnect - reuse connection
            pass
    
    def execute_query(
        self,
        query: str,
        params: Optional[tuple] = None,
        return_dataframe: bool = True
    ) -> pd.DataFrame | List[Dict[str, Any]]:
        """
        Execute a SQL query and return results.
        
        Args:
            query: SQL query string
            params: Query parameters (optional)
            return_dataframe: Return pandas DataFrame (default) or list of dicts
            
        Returns:
            Query results as DataFrame or list of dictionaries
        """
        logger.debug(f"Executing query: {query[:200]}...")
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f"SET QUERY_GOVERNOR_COST_LIMIT {self.query_timeout}")
            
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            # Fetch results
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            rows = cursor.fetchall()
            
            if return_dataframe:
                df = pd.DataFrame.from_records(rows, columns=columns)
                logger.debug(f"Query returned {len(df)} rows")
                return df
            else:
                results = [dict(zip(columns, row)) for row in rows]
                logger.debug(f"Query returned {len(results)} rows")
                return results
    
    def get_table_name(self, base_name: str) -> str:
        """Get full table name with prefix."""
        return f"{self.table_prefix}{base_name.lower()}"
    
    def get_table_schema(self, table_name: str) -> pd.DataFrame:
        """
        Get schema information for a table.
        
        Args:
            table_name: Table name (without prefix)
            
        Returns:
            DataFrame with column information
        """
        full_table_name = self.get_table_name(table_name)
        query = f"""
        SELECT 
            COLUMN_NAME,
            DATA_TYPE,
            IS_NULLABLE,
            CHARACTER_MAXIMUM_LENGTH,
            NUMERIC_PRECISION,
            NUMERIC_SCALE
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_NAME = '{full_table_name}'
        ORDER BY ORDINAL_POSITION
        """
        return self.execute_query(query)
    
    def get_table_sample(
        self,
        table_name: str,
        n_rows: int = 5
    ) -> pd.DataFrame:
        """
        Get sample rows from a table.
        
        Args:
            table_name: Table name (without prefix)
            n_rows: Number of rows to return
            
        Returns:
            DataFrame with sample data
        """
        full_table_name = self.get_table_name(table_name)
        query = f"SELECT TOP {n_rows} * FROM {full_table_name}"
        return self.execute_query(query)
    
    def get_table_stats(self, table_name: str) -> Dict[str, Any]:
        """
        Get basic statistics for a table.
        
        Args:
            table_name: Table name (without prefix)
            
        Returns:
            Dictionary with row count and column count
        """
        full_table_name = self.get_table_name(table_name)
        
        # Get row count
        count_query = f"SELECT COUNT(*) as row_count FROM {full_table_name}"
        count_result = self.execute_query(count_query)
        row_count = count_result.iloc[0]['row_count']
        
        # Get column info
        schema = self.get_table_schema(table_name)
        
        return {
            "table_name": full_table_name,
            "row_count": row_count,
            "column_count": len(schema),
            "columns": schema['COLUMN_NAME'].tolist()
        }
    
    def list_tables(self) -> List[str]:
        """
        List all tables with the configured prefix.
        
        Returns:
            List of table names
        """
        query = f"""
        SELECT TABLE_NAME
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_TYPE = 'BASE TABLE'
        AND TABLE_NAME LIKE '{self.table_prefix}%'
        ORDER BY TABLE_NAME
        """
        result = self.execute_query(query)
        return result['TABLE_NAME'].tolist()
    
    def test_connection(self) -> bool:
        """
        Test the database connection.
        
        Returns:
            True if connection successful, False otherwise
        """
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT 1 as test")
                result = cursor.fetchone()
                return result[0] == 1
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return False


class FabricConnectorPool:
    """
    Connection pool for Fabric SQL connections.
    Manages multiple connections for concurrent access.
    """
    
    def __init__(
        self,
        connector_config: Dict[str, Any],
        pool_size: int = 5
    ):
        """
        Initialize connection pool.
        
        Args:
            connector_config: Configuration for FabricConnector
            pool_size: Maximum number of connections
        """
        self.connector_config = connector_config
        self.pool_size = pool_size
        self._pool: List[FabricConnector] = []
        self._available: List[FabricConnector] = []
        
    def _create_connector(self) -> FabricConnector:
        """Create a new connector instance."""
        return FabricConnector(**self.connector_config)
    
    def acquire(self) -> FabricConnector:
        """
        Acquire a connector from the pool.
        
        Returns:
            FabricConnector instance
        """
        if self._available:
            return self._available.pop()
        elif len(self._pool) < self.pool_size:
            connector = self._create_connector()
            self._pool.append(connector)
            return connector
        else:
            raise RuntimeError("Connection pool exhausted")
    
    def release(self, connector: FabricConnector):
        """
        Release a connector back to the pool.
        
        Args:
            connector: Connector to release
        """
        if connector in self._pool:
            self._available.append(connector)
    
    def close_all(self):
        """Close all connections in the pool."""
        for connector in self._pool:
            connector.disconnect()
        self._pool.clear()
        self._available.clear()
    
    @contextmanager
    def connection(self):
        """
        Context manager for pool connection.
        
        Usage:
            with pool.connection() as connector:
                df = connector.execute_query(query)
        """
        connector = self.acquire()
        try:
            yield connector
        finally:
            self.release(connector)
