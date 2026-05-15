# Bike Operations Enterprise RCA — Architecture (Microsoft Fabric Target)

This document is the authoritative architecture for the secure bike operations
enterprise RCA platform. It is **Microsoft Fabric specific** for the OLAP layer
while keeping Azure SQL PaaS for OLTP, AKS for the API and MCP runtime, and
Azure AI Foundry for the agent runtime.

> Companion files:
> - [DEPLOYMENT.md](DEPLOYMENT.md) — step-by-step deployment runbook.
> - [SECURE_BIKE_OPS_AZURE.md](SECURE_BIKE_OPS_AZURE.md) — secure-network details.

## 1. Goals and constraints

- Single resource group, two VNets (operations and Foundry), peered.
- OLTP in Azure SQL PaaS, one database per business unit, public access disabled.
- OLAP in Microsoft Fabric: per-domain Lakehouse on OneLake plus a curated gold
  Warehouse, on a private Fabric capacity.
- Notebooks and pipelines in Fabric for ETL (OLTP → bronze → silver → gold).
- Foundry agents reach data only through private MCP services on AKS.
- No business data path traverses the public internet.

## 2. Logical architecture

```text
+-----------------------------------------------------------------------------+
|                              Experience Layer                               |
|  Internal callers (apps, tools) reach https://api.bikeops.internal          |
+-------------------------------------+---------------------------------------+
                                      |
                                      v
+-----------------------------------------------------------------------------+
|                      Foundry Agent Runtime (private)                        |
|                                                                             |
|  BikeOpsEnterpriseMasterAgent                                               |
|    +-- BikeOpsPartsAgent          +-- BikeOpsProductionAgent                |
|    +-- BikeOpsLogisticsAgent      +-- BikeOpsSalesAgent                     |
|                                                                             |
|  Tools: private MCP (OLTP) + private MCP (Fabric OLAP). No public tools.    |
+-------------------------------------+---------------------------------------+
                                      |
                +---------------------+----------------------+
                |                                            |
                v                                            v
+----------------------------+              +-------------------------------------+
|  Private MCP - OLTP (AKS)  |              |  Private MCP - Fabric OLAP (AKS)    |
|  src/mcp/sql_mcp_server.py |              |  src/mcp/fabric_sql_mcp_server.py   |
|  sql-mcp.bikeops.internal  |              |  fabric-mcp.bikeops.internal        |
+-------------+--------------+              +-----------------+-------------------+
              |                                                |
              v                                                v
+----------------------------+              +-------------------------------------+
|  Azure SQL PaaS (OLTP)     |              |  Microsoft Fabric workspace         |
|  bikeops_master            |              |  bike-ops-analytics                 |
|  bikeops_parts             |  ETL via     |   +- lh_bikeops_parts               |
|  bikeops_production        |  Fabric      |   +- lh_bikeops_production          |
|  bikeops_logistics         |  notebooks + |   +- lh_bikeops_logistics           |
|  bikeops_sales             |  pipelines   |   +- lh_bikeops_sales               |
|  Private Endpoint only     +------------->|   +- Warehouse: bikeops_gold        |
+----------------------------+              +-------------------------------------+
              ^                                                |
              |                                                |
        Fabric managed PE -------------- private link to ------+
        (Workspace -> SQL)              Fabric tenant
```

## 3. Data architecture

### 3.1 OLTP (Azure SQL PaaS)

- One server, five databases: `bikeops_master`, `bikeops_parts`,
  `bikeops_production`, `bikeops_logistics`, `bikeops_sales`.
- Public network access disabled, reachable only via the SQL private endpoint
  in the operations VNet.
- Synthetic seed lives under [data/sql/bike_ops](../data/sql/bike_ops).

### 3.2 OLAP (Microsoft Fabric)

| Layer | Fabric item | Storage | Loaded by |
| --- | --- | --- | --- |
| Bronze | `lh_bikeops_<domain>` Lakehouse | OneLake Delta | [fabric/notebooks/01_bronze_ingest_from_oltp.py](../fabric/notebooks/01_bronze_ingest_from_oltp.py) |
| Silver | Same Lakehouse, `silver_*` tables | OneLake Delta | [fabric/notebooks/02_silver_curate.py](../fabric/notebooks/02_silver_curate.py) |
| Gold   | `bikeops_gold` Warehouse | Warehouse storage | [fabric/warehouse/03_gold_warehouse_load.sql](../fabric/warehouse/03_gold_warehouse_load.sql) |

- One Lakehouse per business unit so Fabric workspace permissions match the
  domain ownership model.
- Gold Warehouse holds conformed dimensions and enterprise KPI facts used by
  the master agent.
- All Fabric items live in workspace `bike-ops-analytics`, bound to a private
  Fabric capacity (`Microsoft.Fabric/capacities`, SKU `F2`+).

### 3.3 ETL flow

```text
Azure SQL OLTP  --(JDBC over Fabric managed PE)-->  Bronze Delta (Lakehouse)
                                                          |
                                                          v
                                                  Silver Delta (Lakehouse)
                                                          |
                                                          v
                                            Gold Warehouse (bikeops_gold)
```

- Fabric workspace identity holds `db_datareader` on each OLTP database.
- Fabric managed private endpoint to the Azure SQL server is required so
  Fabric Spark sessions never use a public path.
- A Fabric pipeline runs the bronze and silver notebooks per domain, then
  triggers the gold warehouse script.

## 4. Agent architecture

The master agent and specialists are defined in
[src/agents/bike_ops_agents.py](../src/agents/bike_ops_agents.py).
Domain metadata is in [src/data/bike_ops_metadata.py](../src/data/bike_ops_metadata.py)
and Fabric layout in [src/data/fabric_metadata.py](../src/data/fabric_metadata.py).

| Agent | Owns | OLTP database | Fabric Lakehouse |
| --- | --- | --- | --- |
| BikeOpsEnterpriseMasterAgent | Enterprise routing, KPIs, handoff policy | `bikeops_master` | Reads gold `bikeops_gold` |
| BikeOpsPartsAgent | Suppliers, components, inventory | `bikeops_parts` | `lh_bikeops_parts` |
| BikeOpsProductionAgent | Plants, builds, downtime, scrap | `bikeops_production` | `lh_bikeops_production` |
| BikeOpsLogisticsAgent | Carriers, shipments, exceptions | `bikeops_logistics` | `lh_bikeops_logistics` |
| BikeOpsSalesAgent | Dealer demand, revenue, margin | `bikeops_sales` | `lh_bikeops_sales` |

Each `AgentHandoff` produced by the master now carries:

- `database` — domain OLTP database for transactional facts.
- `fabric_lakehouse` and `fabric_sql_endpoint_database` — domain OLAP layer.
- `fabric_warehouse` — `bikeops_gold` for cross-domain comparisons.
- `private_tool_endpoint` — OLTP MCP path.
- `private_fabric_mcp_endpoint` — Fabric MCP path.

## 5. Tool architecture

| Tool | File | Scope |
| --- | --- | --- |
| OLTP SQL MCP | [src/mcp/sql_mcp_server.py](../src/mcp/sql_mcp_server.py) | Read-only SELECT, table-allowlisted per domain, against Azure SQL via private endpoint. |
| Fabric SQL MCP | [src/mcp/fabric_sql_mcp_server.py](../src/mcp/fabric_sql_mcp_server.py) | Read-only SELECT against Fabric Lakehouse SQL endpoints (silver) and the gold Warehouse. |
| Bike Ops API | [src/api/bike_ops_api.py](../src/api/bike_ops_api.py) | Exposes `/architecture`, `/domains`, `/investigations`. |

Both MCPs run in AKS as separate Deployments behind internal load balancers:
`sql-mcp.bikeops.internal` (10.40.0.51) and `fabric-mcp.bikeops.internal`
(10.40.0.52). Foundry agents call them through the injected agent subnet that
peers into the operations VNet.

## 6. Network architecture

| VNet | CIDR | Contents |
| --- | --- | --- |
| Operations | `10.40.0.0/16` | AKS, internal LBs (API, OLTP MCP, Fabric MCP), Azure SQL PE, ACR PE, Key Vault PE, Azure Firewall. |
| Foundry | `10.41.0.0/16` | Foundry account VNet injection (agent subnet delegated to `Microsoft.App/environments`), private endpoints for BYO Storage, Search, Cosmos. |

- Peering between the two VNets carries agent to MCP traffic only.
- Azure Firewall is the only egress path for AKS, with a narrow allowlist for
  Entra, ARM, MCR, Azure Monitor, and platform package mirrors.
- Microsoft Fabric is reached via tenant-level Fabric private link plus the
  workspace managed private endpoint to Azure SQL.
- No business data services have public network access enabled.

## 7. Security and governance

- Azure SQL: Entra-only auth, public access disabled, PE only, AKS pods auth
  with workload identity (`ActiveDirectoryMsi`).
- Fabric: tenant private link enabled, workspace bound to private capacity,
  workspace identity authenticates to Azure SQL via Entra and to OneLake via
  workspace RBAC, MCP authenticates as the AKS pod identity.
- ACR, Key Vault, Storage, Search, Cosmos: all private endpoints, public
  access disabled.
- Foundry: VNet injection at account creation, BYO Storage / Search / Cosmos,
  capability host wired to private connections.
- MCP: SELECT-only guard, single-statement, table allowlist per domain.

## 8. Observability

- Log Analytics workspace receives AKS, Azure SQL, ACR, Key Vault, Foundry,
  and Storage diagnostics.
- Application Insights is provisioned for the API and MCP services.
- Fabric workspace activity is captured by the Fabric admin monitoring
  workspace; route via Microsoft Purview if compliance requires it.

## 9. Future graph layer

Reserved for phase 2:

- Cosmos DB Gremlin with private endpoint, or
- Neo4j on AKS with internal load balancer and private storage.

Backlog items are tracked in `bikeops_master.dbo.graph_integration_backlog`.

## 10. File map

| Concern | Files |
| --- | --- |
| OLTP infra | [infra/bicep/bike-ops-secure/secure-bike-ops.bicep](../infra/bicep/bike-ops-secure/secure-bike-ops.bicep) |
| Subscription entrypoint | [infra/bicep/bike-ops-secure/main.bicep](../infra/bicep/bike-ops-secure/main.bicep) |
| Fabric capacity | [infra/bicep/bike-ops-secure/fabric-capacity.bicep](../infra/bicep/bike-ops-secure/fabric-capacity.bicep) |
| Fabric workspace provisioning | [scripts/provision_fabric_workspace.py](../scripts/provision_fabric_workspace.py) |
| Fabric ETL | [fabric/notebooks/01_bronze_ingest_from_oltp.py](../fabric/notebooks/01_bronze_ingest_from_oltp.py), [fabric/notebooks/02_silver_curate.py](../fabric/notebooks/02_silver_curate.py), [fabric/warehouse/03_gold_warehouse_load.sql](../fabric/warehouse/03_gold_warehouse_load.sql) |
| OLTP MCP | [src/mcp/sql_mcp_server.py](../src/mcp/sql_mcp_server.py) |
| Fabric MCP | [src/mcp/fabric_sql_mcp_server.py](../src/mcp/fabric_sql_mcp_server.py) |
| API | [src/api/bike_ops_api.py](../src/api/bike_ops_api.py) |
| Master agent | [src/agents/bike_ops_agents.py](../src/agents/bike_ops_agents.py) |
| AKS manifests | [deploy/k8s/kustomization.yaml](../deploy/k8s/kustomization.yaml) |
| Synthetic data | [data/sql/bike_ops](../data/sql/bike_ops) |
