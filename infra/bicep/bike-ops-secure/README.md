# Secure Bike Operations Azure Deployment

This Bicep slice builds a new resource group for a private bike-manufacturer operations platform:

- Private AKS cluster in the operations VNet.
- Azure SQL logical server with separate synthetic databases for master, parts, production, logistics, and sales.
- Azure AI Foundry account and project in the same resource group but a separate Foundry VNet.
- Foundry Agent Service network injection into a dedicated subnet delegated to `Microsoft.App/environments`.
- BYO Foundry Storage, Azure AI Search, and Cosmos DB resources with public network access disabled.
- Private endpoints and private DNS for SQL, ACR, Key Vault, Foundry, Storage, Search, and Cosmos DB.
- VNet peering between the operations and Foundry VNets.
- Internal DNS records for the AKS-hosted API and SQL MCP service.
- Azure Firewall as the only default egress path for AKS workloads.

## Deploy

Run a what-if first:

```powershell
az deployment sub what-if `
  --location eastus2 `
  --template-file infra/bicep/bike-ops-secure/main.bicep `
  --parameters resourceGroupName=rg-bike-ops-secure namePrefix=bikeops sqlAdminPassword='<secure-password>'
```

Deploy after the what-if is clean:

```powershell
az deployment sub create `
  --location eastus2 `
  --template-file infra/bicep/bike-ops-secure/main.bicep `
  --parameters resourceGroupName=rg-bike-ops-secure namePrefix=bikeops sqlAdminPassword='<secure-password>'
```

## Required Provider Registrations

The private Foundry Agent Service path requires these providers before deployment:

- `Microsoft.CognitiveServices`
- `Microsoft.Storage`
- `Microsoft.Search`
- `Microsoft.DocumentDB`
- `Microsoft.Network`
- `Microsoft.App`
- `Microsoft.ContainerService`
- `Microsoft.KeyVault`
- `Microsoft.Sql`

## Security Notes

- Public network access is disabled on SQL, ACR, Key Vault, Foundry, Storage, Search, Cosmos DB, Log Analytics, and Application Insights.
- The AKS API server is private and has no public FQDN.
- The application API and SQL MCP service are intended to be exposed only through internal Kubernetes load balancers at `api.bikeops.internal` and `sql-mcp.bikeops.internal`.
- The design intentionally avoids Bing, web search, SharePoint grounding, and other public-endpoint Foundry tools.
- Azure Firewall allows only platform dependency FQDNs for provisioning/runtime dependencies. Business data paths stay on private endpoints or peered VNet addresses.

## Foundry Private-Network Constraints

Foundry Agent Service network injection must be present when the Foundry account is created. Current Foundry limitations also mean you should use prompt agents plus private MCP/OpenAPI/A2A tools for this design rather than Foundry hosted agents that need a private ACR pull path.

The delegated agent subnet is dedicated to this Foundry account. If a capability-host deployment fails after the service association link is created, redeploy with a new agent subnet or new VNet rather than reusing the contaminated subnet.# Secure Bike Operations Azure Deployment

This Bicep slice creates a greenfield, private Azure environment for a synthetic bike manufacturer operations RCA system.

## Topology

- One new resource group.
- Operations VNet `10.40.0.0/16` for private AKS, Azure SQL private endpoint, ACR private endpoint, and Key Vault private endpoint.
- Foundry VNet `10.41.0.0/16` for Foundry Agent Service network injection and Foundry/BYO-resource private endpoints.
- VNet peering between the operations and Foundry VNets.
- Azure SQL logical server with separate databases: `bikeops_master`, `bikeops_parts`, `bikeops_production`, `bikeops_logistics`, and `bikeops_sales`.
- Foundry account and project with public network access disabled, BYO Storage/Search/Cosmos resources, private endpoints, and an agent capability host.
- Private DNS for Azure SQL, ACR, Key Vault, Storage blob, Azure AI Search, Cosmos DB, Foundry endpoints, plus internal app names `api.bikeops.internal` and `mcp.bikeops.internal`.

## Important Security Notes

- The app and MCP endpoints are intended to be exposed through internal AKS load balancers only.
- The Foundry design is for private prompt agents plus private MCP/OpenAPI/A2A tools. Do not enable Bing, Websearch, SharePoint grounding, or any public endpoint tool if the requirement is no business data over the public internet.
- Foundry outbound network injection must be present when the Foundry account is created. Do not try to retrofit it onto an existing account.
- The delegated Foundry agent subnet is dedicated to this Foundry account and uses `Microsoft.App/environments` delegation.
- The SQL admin login is only for initial bootstrap and synthetic data loading. Runtime access should be moved to managed identity and contained database users.

## Deployment

Run a what-if first:

```powershell
az deployment sub what-if `
  --location eastus2 `
  --template-file infra/bicep/bike-ops-secure/main.bicep `
  --parameters @infra/bicep/bike-ops-secure/main.parameters.example.json
```

Deploy after replacing the bootstrap password:

```powershell
az deployment sub create `
  --location eastus2 `
  --template-file infra/bicep/bike-ops-secure/main.bicep `
  --parameters @infra/bicep/bike-ops-secure/main.parameters.example.json
```

## Post-Deployment Checks

From inside either peered VNet, verify private DNS:

```powershell
nslookup api.bikeops.internal
nslookup mcp.bikeops.internal
nslookup <sql-server-name>.database.windows.net
nslookup <foundry-account-name>.services.ai.azure.com
```

Every lookup should resolve to an RFC1918 private IP. Public network access should remain disabled on Foundry, SQL, Storage, Search, Cosmos DB, ACR, Key Vault, Log Analytics, and Application Insights.