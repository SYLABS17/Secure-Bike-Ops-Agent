# Fabric assets

This folder holds the OLAP layer that runs inside the bike operations
Microsoft Fabric workspace `bike-ops-analytics`.

Layout

- [notebooks/01_bronze_ingest_from_oltp.py](notebooks/01_bronze_ingest_from_oltp.py)
  PySpark notebook that reads the per-domain Azure SQL OLTP database over the
  Fabric managed private endpoint and writes bronze Delta tables to the domain
  Lakehouse in OneLake.
- [notebooks/02_silver_curate.py](notebooks/02_silver_curate.py)
  PySpark notebook that produces curated silver Delta tables in the same
  Lakehouse. Silver tables are what specialist agents query through the
  Fabric Lakehouse SQL endpoint MCP.
- [warehouse/03_gold_warehouse_load.sql](warehouse/03_gold_warehouse_load.sql)
  T-SQL script that builds the conformed dimensions and fact tables in the
  gold `bikeops_gold` Warehouse using cross-Lakehouse three-part references.

How to deploy

1. Run [scripts/provision_fabric_workspace.py](../scripts/provision_fabric_workspace.py)
   from inside the private VNet. This binds the Fabric capacity, creates the
   workspace, the per-domain Lakehouses, the gold Warehouse, and requests the
   managed private endpoint to the OLTP Azure SQL server.
2. An Azure SQL admin approves the pending PE on the OLTP SQL server.
3. Import the two notebooks into the Fabric workspace and attach each one to
   the matching domain Lakehouse.
4. Build a Fabric pipeline that runs `01_bronze_ingest_from_oltp.py` then
   `02_silver_curate.py` for each domain in `parts`, `production`, `logistics`,
   `sales`.
5. Run `03_gold_warehouse_load.sql` in the `bikeops_gold` Warehouse.

Security

- The workspace identity must be granted `db_datareader` on each OLTP
  database as an Entra-only SQL user.
- Fabric tenant private link must be enabled so the workspace SQL endpoint
  resolves only to private addresses.
- The MCP server in [src/mcp/fabric_sql_mcp_server.py](../src/mcp/fabric_sql_mcp_server.py)
  is read-only and table-allowlisted per domain.
