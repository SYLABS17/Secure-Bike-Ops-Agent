# Bike Operations Enterprise RCA — Deployment (Microsoft Fabric Target)

This is the deployment runbook. Follow the sections in order. Every step keeps
business data on private networks. Public endpoints are only used for control
plane operations (Entra, ARM, MCR, Fabric REST).

> Architecture: [ARCHITECTURE.md](ARCHITECTURE.md)
> Network detail: [SECURE_BIKE_OPS_AZURE.md](SECURE_BIKE_OPS_AZURE.md)

## 1. Prerequisites

| Requirement | Notes |
| --- | --- |
| Azure subscription, Owner on target scope | Required to create RG-level role assignments and Fabric capacity. |
| Microsoft Fabric tenant admin access | Required to enable Fabric tenant private link and approve managed private endpoints. |
| Entra ID group(s) for Fabric capacity admins and SQL AAD admins | Object IDs are passed to Bicep. |
| Region with capacity for AKS, Azure SQL, Foundry, Fabric F2+, AI Search, Cosmos DB | `eastus2` and `westus3` are commonly tested. |
| `az` CLI 2.60+, `bicep` 0.27+ | The repo scripts call `az bicep build` and `az deployment sub create`. |
| `kubectl` 1.29+ | For AKS manifests. |
| A jumpbox or self-hosted runner inside the operations VNet | Required to run SQL seeding, Fabric REST calls, and ACR pushes after public access is disabled. |

## 2. One-time tenant prep

1. Enable Microsoft Fabric tenant private link in the Fabric admin portal.
2. Create an Entra group for Fabric capacity admins (for example,
   `g-fabric-bikeops-admins`) and capture its object ID.
3. Create an Entra group for SQL AAD admins (for example,
   `g-sql-bikeops-admins`) and capture its object ID.
4. Register Azure resource providers (run once per subscription):

```powershell
az provider register --namespace Microsoft.ContainerService
az provider register --namespace Microsoft.Sql
az provider register --namespace Microsoft.ContainerRegistry
az provider register --namespace Microsoft.KeyVault
az provider register --namespace Microsoft.Network
az provider register --namespace Microsoft.OperationalInsights
az provider register --namespace Microsoft.Insights
az provider register --namespace Microsoft.CognitiveServices
az provider register --namespace Microsoft.Search
az provider register --namespace Microsoft.DocumentDB
az provider register --namespace Microsoft.Storage
az provider register --namespace Microsoft.Fabric
az provider register --namespace Microsoft.App
```

## 3. Deploy Azure infra (RG, VNets, AKS, SQL, Foundry, Fabric capacity)

Edit a parameters file based on the example:

```powershell
Copy-Item infra\bicep\bike-ops-secure\main.parameters.example.json `
          infra\bicep\bike-ops-secure\main.parameters.json
```

Set at minimum:

- `resourceGroupName`, `location`
- `sqlAdminLogin`, `sqlAdminPassword` (secure)
- `sqlAadAdminObjectId`, `sqlAadAdminLogin`
- `fabricCapacityAdmins` (array of object IDs or UPNs)
- `fabricSkuName` (`F2` for the smallest production-grade SKU)

What-if and deploy:

```powershell
./scripts/deploy_bike_ops_secure.ps1 -WhatIfOnly
./scripts/deploy_bike_ops_secure.ps1
```

The deployment provisions:

- Operations VNet `10.40.0.0/16` and Foundry VNet `10.41.0.0/16`, peered.
- Private AKS, ACR, Key Vault, Azure SQL server with five databases, all
  private endpoint.
- Azure AI Foundry account with VNet injection into the Foundry agent subnet.
- Microsoft Fabric capacity (`Microsoft.Fabric/capacities`) bound to the Entra
  admins you specified.
- Internal DNS records for `api.bikeops.internal`, `sql-mcp.bikeops.internal`,
  `fabric-mcp.bikeops.internal`.

Capture outputs (you will need them later):

```powershell
$rg = "rg-bike-ops-secure"
$out = az deployment sub show --name <deployment-name> --query properties.outputs -o json | ConvertFrom-Json
$out.acrLoginServer.value
$out.sqlServerFqdn.value
$out.fabricCapacityId.value
$out.privateApiFqdn.value
$out.privateMcpFqdn.value
$out.privateFabricMcpFqdn.value
```

## 4. Seed the OLTP databases

Run from a jumpbox inside the operations VNet (no public path exists to SQL).

```powershell
$env:BIKE_OPS_SQL_SERVER = $out.sqlServerFqdn.value
$env:BIKE_OPS_SQL_ADMIN_USER = "sqladminuser"
$env:BIKE_OPS_SQL_ADMIN_PASSWORD = "<bootstrap-password>"
python scripts/seed_bike_ops_sql.py --auth-mode sql
```

Then rotate the SQL admin secret out of the jumpbox and rely on Entra-only
auth from AKS pods.

## 5. Provision the Microsoft Fabric workspace

Still on the same jumpbox (the script needs Fabric REST and Azure SQL ARM
visibility):

```powershell
$sqlServerArmId = az sql server show -g $rg -n <sql-server-name> --query id -o tsv
python scripts/provision_fabric_workspace.py `
  --capacity-id $out.fabricCapacityId.value `
  --sql-server-resource-id $sqlServerArmId `
  --sql-server-fqdn $out.sqlServerFqdn.value
```

This:

1. Creates Fabric workspace `bike-ops-analytics`, bound to the new capacity.
2. Creates Lakehouses `lh_bikeops_parts`, `lh_bikeops_production`,
   `lh_bikeops_logistics`, `lh_bikeops_sales`.
3. Creates Warehouse `bikeops_gold`.
4. Requests a Fabric managed private endpoint to the Azure SQL server.

Approve the pending PE on the Azure SQL server:

```powershell
az network private-endpoint-connection list `
  --id $sqlServerArmId --query "[?properties.provisioningState=='Pending']"

az network private-endpoint-connection approve `
  --id <connection-id-from-previous-output> --description "Approved for Fabric workspace bike-ops-analytics"
```

Grant the Fabric workspace identity `db_datareader` on each OLTP database
(run as a SQL AAD admin from inside the VNet):

```sql
CREATE USER [bike-ops-analytics] FROM EXTERNAL PROVIDER;
ALTER ROLE db_datareader ADD MEMBER [bike-ops-analytics];
```

## 6. Load the Fabric OLAP layer

In the Fabric portal (reached over Fabric private link):

1. Open workspace `bike-ops-analytics`.
2. Import [fabric/notebooks/01_bronze_ingest_from_oltp.py](../fabric/notebooks/01_bronze_ingest_from_oltp.py)
   and [fabric/notebooks/02_silver_curate.py](../fabric/notebooks/02_silver_curate.py).
3. Set notebook parameters per domain (`parts`, `production`, `logistics`,
   `sales`) and the OLTP server FQDN.
4. Build a Fabric pipeline that runs the bronze notebook then the silver
   notebook for each of the four domains.
5. In the `bikeops_gold` Warehouse, run [fabric/warehouse/03_gold_warehouse_load.sql](../fabric/warehouse/03_gold_warehouse_load.sql).

## 7. Build and push the runtime image to private ACR

From the jumpbox (ACR public access is disabled, build over PE):

```powershell
./scripts/build_push_bike_ops_images.ps1 -AcrName <acr-name>
```

This pushes a single image used by both the API and the two MCP servers.

## 8. Configure AKS and apply manifests

```powershell
az aks get-credentials -g $rg -n <aks-name> --overwrite-existing
```

Update placeholders in [deploy/k8s/configmap.yaml](../deploy/k8s/configmap.yaml)
and the deployment files:

- `REPLACE_ACR_LOGIN_SERVER` → ACR login server.
- `REPLACE_SQL_SERVER` → Azure SQL server FQDN.
- `REPLACE_FABRIC_WORKSPACE_ID` → Fabric workspace SQL endpoint hostname
  (`<workspace-id>.datawarehouse.fabric.microsoft.com`). Read it from the
  Fabric workspace settings.
- `REPLACE_API_MANAGED_IDENTITY_CLIENT_ID` → client ID of the API user-assigned
  managed identity output by the deployment.

Apply:

```powershell
kubectl apply -k deploy/k8s
kubectl get svc -n bike-ops
```

You should see internal IPs `10.40.0.50`, `10.40.0.51`, `10.40.0.52` for the
three internal load balancers.

Grant the AKS pod identity SQL access:

- On Azure SQL: create AAD user from the user-assigned identity, add
  `db_datareader` on each OLTP database.
- On Fabric: add the AAD user-assigned identity as a workspace `Viewer`, then
  grant `db_datareader` on each Lakehouse SQL endpoint and the Warehouse.

## 9. Wire Foundry agents

In Azure AI Foundry (private portal):

1. Open project `bike-ops-project`.
2. Add private OpenAPI / MCP tools that point at:
   - `http://api.bikeops.internal/...`
   - `http://sql-mcp.bikeops.internal/mcp` (OLTP)
   - `http://fabric-mcp.bikeops.internal/mcp` (Fabric OLAP)
3. Disable any public-internet grounding tools (Bing, web search, SharePoint,
   browser automation).

## 10. Validation

Run from inside the VNet.

```powershell
nslookup api.bikeops.internal
nslookup sql-mcp.bikeops.internal
nslookup fabric-mcp.bikeops.internal
nslookup <sql-server>.database.windows.net
nslookup <workspace-id>.datawarehouse.fabric.microsoft.com
```

All must resolve to private IPs. Then health and architecture checks:

```powershell
curl http://api.bikeops.internal/healthz
curl http://api.bikeops.internal/architecture | jq .olap
```

The `architecture` response must show `"engine": "Microsoft Fabric (OneLake Lakehouse + Warehouse)"`
and the four domain Lakehouses.

End-to-end query test:

```powershell
curl -X POST http://api.bikeops.internal/investigations `
  -H "Content-Type: application/json" `
  -d '{ "question": "Why did dealer revenue drop in EMEA last quarter?" }'
```

The plan should hand off to sales, logistics, production, and parts in order
and reference `lh_bikeops_*` lakehouses and `bikeops_gold`.

## 11. Day-2 operations

- Rotate any SQL bootstrap secrets, then disable SQL admin login. From this
  point, all access is Entra-only.
- Schedule the Fabric pipeline to run nightly per domain.
- Monitor:
  - AKS pod health and ingress IP reachability.
  - Azure SQL DTU/vCore usage.
  - Fabric capacity utilization (CU%).
  - Fabric pipeline run history and notebook errors.
  - Foundry agent runs and tool latency.
- Patch:
  - AKS node images monthly.
  - ODBC Driver 18 in the container image when Microsoft releases updates.
  - Fabric notebooks alongside any OLTP schema changes.
