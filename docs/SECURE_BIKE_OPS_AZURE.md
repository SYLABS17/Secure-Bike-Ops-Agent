# Secure Bike Operations Azure Architecture

This is the greenfield target for a synthetic bike manufacturer operations platform. It creates a new resource group, keeps the application and Foundry in separate VNets, keeps business data paths private, and adds a Microsoft Fabric OLAP layer for big-data notebooks and ETL.

> Read [ARCHITECTURE.md](ARCHITECTURE.md) and [DEPLOYMENT.md](DEPLOYMENT.md) for the full Fabric-target design and runbook. This doc focuses on the secure-network shape.

## What Gets Built

The Bicep under [infra/bicep/bike-ops-secure](../infra/bicep/bike-ops-secure) creates:

- Operations VNet `10.40.0.0/16` for private AKS, Azure SQL private endpoint, ACR private endpoint, and Key Vault private endpoint.
- Foundry VNet `10.41.0.0/16` for Foundry Agent Service VNet injection and private endpoints.
- Private AKS cluster with Workload Identity enabled.
- Azure SQL PaaS server (OLTP) with five databases: `bikeops_master`, `bikeops_parts`, `bikeops_production`, `bikeops_logistics`, and `bikeops_sales`.
- Microsoft Fabric capacity (`Microsoft.Fabric/capacities`, default SKU `F2`) for the OLAP layer (Lakehouse, Warehouse, notebooks, pipelines).
- Private Azure AI Foundry account and project with public network access disabled.
- BYO Foundry Storage, Azure AI Search, and Cosmos DB dependencies with private endpoints.
- Foundry project capability host wired to the BYO connections for Standard Agent private networking.
- Private DNS zones for SQL, ACR, Key Vault, Storage blob, Search, Cosmos DB, and Foundry endpoints.
- Internal app DNS: `api.bikeops.internal`, `sql-mcp.bikeops.internal`, and `fabric-mcp.bikeops.internal`.
- Azure Firewall as the AKS default egress path for platform dependencies.

## Agent Architecture

The central API exposes a master-agent plan through [src/api/bike_ops_api.py](../src/api/bike_ops_api.py). The actual handoff model is in [src/agents/bike_ops_agents.py](../src/agents/bike_ops_agents.py).

The master agent is `BikeOpsEnterpriseMasterAgent`. It delegates to:

- `BikeOpsPartsAgent`, scoped to `bikeops_parts`.
- `BikeOpsProductionAgent`, scoped to `bikeops_production`.
- `BikeOpsLogisticsAgent`, scoped to `bikeops_logistics`.
- `BikeOpsSalesAgent`, scoped to `bikeops_sales`.

The central master database is `bikeops_master`. It stores enterprise KPI snapshots, handoff policy, and the graph integration backlog.

## Private MCP Tooling

[src/mcp/sql_mcp_server.py](../src/mcp/sql_mcp_server.py) is the code-only OLTP SQL MCP server (Azure SQL). [src/mcp/fabric_sql_mcp_server.py](../src/mcp/fabric_sql_mcp_server.py) is the Fabric OLAP MCP server (Lakehouse SQL endpoints + gold Warehouse). Both are deliberately read-only:

- Only `SELECT` is allowed.
- DDL, DML, procedure execution, grants, backup, and restore are blocked.
- Domain queries are restricted to that domain's allowlisted tables.
- Each business-unit agent gets a separate database boundary.

The AKS manifest exposes them internally at `sql-mcp.bikeops.internal` and `fabric-mcp.bikeops.internal`. Foundry agents should use private MCP/OpenAPI/A2A tool paths through the injected Foundry agent subnet and peered VNet. Do not use public endpoint tools for this compliance profile.

## Synthetic Data

The SQL data pack is under [data/sql/bike_ops](../data/sql/bike_ops). Seed it from a machine inside the operations VNet, a Bastion-connected jumpbox, or a private AKS job:

```powershell
$env:BIKE_OPS_SQL_SERVER = "<sql-server>.database.windows.net"
$env:BIKE_OPS_SQL_ADMIN_USER = "sqladminuser"
$env:BIKE_OPS_SQL_ADMIN_PASSWORD = "<bootstrap-password>"
python scripts/seed_bike_ops_sql.py --auth-mode sql
```

Because SQL public network access is disabled, this command will not work from an ordinary public workstation unless you are connected through VPN, ExpressRoute, Bastion, or another private path into the VNet.

## Deployment Flow

1. Confirm subscription and region capacity for AKS, Azure SQL, Azure AI Foundry, Azure AI Search, Cosmos DB, and the selected model deployment.
2. Run provider registration and a what-if:

```powershell
./scripts/deploy_bike_ops_secure.ps1 -WhatIfOnly
```

3. Deploy:

```powershell
./scripts/deploy_bike_ops_secure.ps1
```

4. Build and push the runtime image:

```powershell
./scripts/build_push_bike_ops_images.ps1 -AcrName <acr-name-from-deployment>
```

5. Replace placeholders in [deploy/k8s](../deploy/k8s), then apply:

```powershell
az aks get-credentials --resource-group rg-bike-ops-secure --name <aks-name>
kubectl apply -k deploy/k8s
```

6. Seed the SQL databases from inside the private network.

## No Public Business Data Path

The intended data paths are private:

- API to SQL: AKS pod -> Azure SQL private endpoint.
- API to Fabric: AKS pod -> Fabric tenant private link -> Lakehouse / Warehouse SQL endpoint.
- Fabric to OLTP: Fabric workspace managed private endpoint -> Azure SQL private link.
- Foundry agent to MCP: Foundry injected agent subnet -> peered VNet -> internal AKS load balancer.
- Foundry to BYO dependencies: Foundry private endpoints for Storage, Search, and Cosmos DB.
- Operator access: VPN, ExpressRoute, or Bastion into the VNets.

Public network access remains disabled on the application data services. Azure Firewall has a narrow allowlist for platform dependencies such as Entra ID token exchange, MCR image pulls, Azure management, and Azure Monitor. Do not send business payloads to those public dependency FQDNs.

## Validation Checklist

Run these checks after deployment:

```powershell
az cognitiveservices account show -g rg-bike-ops-secure -n <foundry-account> --query "properties.publicNetworkAccess"
az sql server show -g rg-bike-ops-secure -n <sql-server> --query "publicNetworkAccess"
az acr show -g rg-bike-ops-secure -n <acr-name> --query "publicNetworkAccess"
az storage account show -g rg-bike-ops-secure -n <storage-name> --query "publicNetworkAccess"
az search service show -g rg-bike-ops-secure -n <search-name> --query "publicNetworkAccess"
az cosmosdb show -g rg-bike-ops-secure -n <cosmos-name> --query "publicNetworkAccess"
```

From inside the VNet, DNS must resolve to private IPs:

```powershell
nslookup api.bikeops.internal
nslookup sql-mcp.bikeops.internal
nslookup <sql-server>.database.windows.net
nslookup <foundry-account>.services.ai.azure.com
nslookup <search-name>.search.windows.net
nslookup <cosmos-name>.documents.azure.com
```

Every result should be RFC1918 private address space. If any endpoint resolves publicly, stop and fix private DNS before running agents.

## Graph DB Next Phase

Two private graph options are reserved:

- Cosmos DB Gremlin: deploy a second Cosmos DB account or database with Gremlin API, disable public network access, add private endpoint and private DNS, then connect it as graph memory.
- Neo4j on AKS: deploy Neo4j as a StatefulSet with private disks, internal load balancer, network policy, backup policy, and private DNS. Do not expose Bolt or Browser publicly.

The current graph backlog table is seeded in `bikeops_master.dbo.graph_integration_backlog` so phase 2 can be tracked by the same master operations agent.

## Known Review Points

- Foundry VNet injection cannot be added later. Recreate the Foundry account if the agent subnet injection is wrong.
- A dedicated Foundry agent subnet is required. Do not share it across Foundry accounts.
- If Foundry capability-host deployment fails after a service association link is created, redeploy with a new agent subnet or VNet.
- Avoid Foundry hosted agents with private ACR in this design; current docs say hosted-agent image pull from private ACR with public access disabled is not supported.
- Add private TLS before production traffic. The first AKS manifests use internal HTTP for bootstrap simplicity.