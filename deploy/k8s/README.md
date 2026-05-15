# Private AKS Runtime

These manifests deploy two internal services into the private AKS cluster:

- `bike-ops-api`: FastAPI enterprise operations RCA API.
- `bike-ops-sql-mcp`: code-only read-only SQL MCP server for Foundry private tools.

Both services use Azure Workload Identity and internal load balancers only.

## Replace Placeholders

Before applying the manifests, replace:

- `REPLACE_ACR_LOGIN_SERVER` with the Bicep output `acrLoginServer`.
- `REPLACE_SQL_SERVER.database.windows.net` with the Bicep output `sqlServerFqdn`.
- `REPLACE_API_MANAGED_IDENTITY_CLIENT_ID` with the Bicep output `apiManagedIdentityClientId`.

## Apply

```powershell
az aks get-credentials --resource-group rg-bike-ops-secure --name <aks-name>
kubectl apply -k deploy/k8s
```

## Private DNS Expectations

The Bicep deployment creates these records:

- `api.bikeops.internal` -> `10.40.0.50`
- `sql-mcp.bikeops.internal` -> `10.40.0.51`

Keep the `loadBalancerIP` values in the Kubernetes services aligned with those DNS records.

## TLS

The first manifest exposes internal HTTP to keep the bootstrap small. For production, put an internal ingress controller or internal Application Gateway in front of both services and terminate private TLS with certificates issued from your enterprise CA or Azure Key Vault backed certificate process.