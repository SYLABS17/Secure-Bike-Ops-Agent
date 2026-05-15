# Bike-Ops Secure Agentic Platform

> Private-VNet, zero-public-endpoint reference implementation of an enterprise agentic application on Azure — Azure AI Foundry + private AKS + Azure SQL (OLTP) + Microsoft Fabric (OLAP) + Azure Firewall egress.

This repository is a working blueprint for running a multi-agent business application **inside a fully private Azure landing zone**. There are no public endpoints on data, compute, or model planes. All ingress is through Private Endpoints; all egress goes through Azure Firewall with an explicit allowlist.

The included business scenario is a bike-manufacturing **dealer revenue / parts / production / logistics** root-cause-analysis workflow, but the architecture is generic — swap the schema and prompts and the same private-VNet topology runs any agentic workload.

---

## Why This Repo Exists

Most agentic samples assume public endpoints, public model APIs, and ad-hoc internet egress. Enterprise security teams reject that. This repo demonstrates the alternative:

- **No public endpoints.** Azure SQL, Foundry, AKS API, ACR, Key Vault, AI Search, Cosmos DB, Storage, and Fabric are all reached over Private Endpoints / Managed Private Endpoints.
- **Egress via Azure Firewall only.** A narrow FQDN allowlist (Entra, ARM, MCR, Azure Monitor) — nothing else leaves the VNet.
- **Workload Identity end-to-end.** Pods authenticate to Azure SQL, Fabric SQL endpoints, Foundry, and Key Vault using federated identity. No connection-string secrets in containers.
- **OLTP and OLAP separated cleanly.** Azure SQL PaaS for transactional reads; Microsoft Fabric Lakehouse + Warehouse for analytical scans. Agents pick the right plane per question.
- **Reproducible.** One Bicep entrypoint provisions everything; one PowerShell script drives the deployment.

---

## Architecture At A Glance

```
                         ┌─────────────────────────────────────────┐
                         │  Azure AI Foundry  (VNet-injected)      │
                         │  - gpt-4o + tools + capability host     │
                         │  - BYO Storage / Search / Cosmos        │
                         └───────────────┬─────────────────────────┘
                                         │ private link
   Operations VNet 10.40.0.0/16          │
   ┌─────────────────────────────────────┴─────────────────────────┐
   │                                                                │
   │   Private AKS (API server private endpoint)                    │
   │   ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐    │
   │   │  bike-ops    │  │  OLTP MCP    │  │  Fabric MCP      │    │
   │   │  FastAPI     │  │  10.40.0.51  │  │  10.40.0.52      │    │
   │   │  10.40.0.50  │  │  (Azure SQL) │  │  (Fabric SQL)    │    │
   │   └──────┬───────┘  └──────┬───────┘  └────────┬─────────┘    │
   │          │                 │                   │              │
   │          │ Workload Identity (federated)       │              │
   │          ▼                 ▼                   ▼              │
   │   ┌──────────────┐   ┌──────────────┐   ┌────────────────┐    │
   │   │  Key Vault   │   │  Azure SQL   │   │  Fabric WS     │    │
   │   │  (PE)        │   │  PaaS (PE)   │   │  Lakehouses +  │    │
   │   │              │   │  5 DBs       │   │  Warehouse     │    │
   │   └──────────────┘   └──────────────┘   └────────────────┘    │
   │                                                                │
   │   ACR (PE) ── Log Analytics ── App Insights                    │
   │                                                                │
   │              ┌─────────────────────────┐                       │
   │              │    Azure Firewall       │  → Entra, ARM,        │
   │              │    (only egress path)   │    MCR, Monitor       │
   │              └─────────────────────────┘                       │
   └────────────────────────────────────────────────────────────────┘
              │
              │ VNet peering
              ▼
       Foundry VNet 10.41.0.0/16  (capability-host subnet, private DNS)
```

Full diagrams, subnet plan, NSG rules, and per-component rationale: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## What Is In The Box

### Infrastructure (Bicep)
- [infra/bicep/bike-ops-secure/main.bicep](infra/bicep/bike-ops-secure/main.bicep) — subscription-scope entry; creates RG, calls module.
- [infra/bicep/bike-ops-secure/secure-bike-ops.bicep](infra/bicep/bike-ops-secure/secure-bike-ops.bicep) — VNets + peering, private AKS, Azure SQL + 5 DBs, Foundry (VNet-injected), AI Search, Cosmos, Storage, Key Vault, ACR, Log Analytics, App Insights, Azure Firewall, all Private Endpoints, Private DNS zones, internal LBs.
- [infra/bicep/bike-ops-secure/fabric-capacity.bicep](infra/bicep/bike-ops-secure/fabric-capacity.bicep) — Microsoft Fabric capacity (`F2` default).
- [scripts/deploy_bike_ops_secure.ps1](scripts/deploy_bike_ops_secure.ps1) — one-shot deploy with `-WhatIfOnly` mode.

### Application (Python)
- [src/api/bike_ops_api.py](src/api/bike_ops_api.py) — FastAPI surface; `/architecture`, `/plan`, `/run`.
- [src/agents/bike_ops_agents.py](src/agents/bike_ops_agents.py) — master + specialist agents with handoff routing across OLTP and OLAP planes.
- [src/mcp/](src/mcp) — two FastMCP servers:
  - OLTP MCP → Azure SQL (5 domain DBs, AAD/MSI auth, SELECT-only guard).
  - Fabric MCP → Fabric SQL endpoint (Lakehouse bronze/silver + Warehouse gold; allowlisted tables).
- [src/data/fabric_metadata.py](src/data/fabric_metadata.py) — Fabric workspace / lakehouse / warehouse layout.

### Fabric Assets
- [fabric/notebooks/01_bronze_ingest_from_oltp.py](fabric/notebooks/01_bronze_ingest_from_oltp.py) — JDBC pull from Azure SQL into bronze Delta over Fabric Managed Private Endpoint.
- [fabric/notebooks/02_silver_curate.py](fabric/notebooks/02_silver_curate.py) — bronze → silver curation.
- [fabric/warehouse/03_gold_warehouse_load.sql](fabric/warehouse/03_gold_warehouse_load.sql) — cross-Lakehouse build of the gold Warehouse.
- [scripts/provision_fabric_workspace.py](scripts/provision_fabric_workspace.py) — REST-driven workspace + lakehouse + warehouse + MPE provisioning (run from jumpbox).

### Kubernetes
- [deploy/k8s/](deploy/k8s) — Deployments, internal LB Services (10.40.0.50/51/52), ConfigMap, Workload Identity ServiceAccount, kustomization.

### Documentation
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — full architecture, Fabric-specific.
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) — 11-section deployment runbook.
- [docs/SECURE_BIKE_OPS_AZURE.md](docs/SECURE_BIKE_OPS_AZURE.md) — security/private-network design notes.

---

## Security Properties

| Property | How it is enforced |
|---|---|
| No public data plane | Azure SQL `publicNetworkAccess=Disabled`; Fabric workspace behind tenant private link + MPEs; Storage / Cosmos / Search / KV / ACR all PE-only |
| Private control plane | AKS API server with private endpoint; Foundry VNet injection + capability host |
| No internet egress except allowlist | Azure Firewall is the only `0.0.0.0/0` next-hop; FQDN rules limited to Entra, ARM, MCR, Azure Monitor |
| No long-lived secrets in pods | Workload Identity → federated tokens for SQL (`ActiveDirectoryMsi`), Fabric REST, Foundry, Key Vault |
| Read-only data tools | MCP query tools allow single-statement `SELECT` only; table allowlists per agent |
| Tenant-isolated AI | gpt-4o served from Foundry inside the customer VNet; no traffic to public OpenAI |
| Auditable | Diagnostic settings → Log Analytics for AKS, SQL, Foundry, Firewall, ACR, KV |

---

## Deployment In Three Phases

Full runbook: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

**Phase 1 — Tenant prep (one-time, by tenant admin)**
- Enable Microsoft Fabric tenant private link.
- Register providers: `Microsoft.ContainerService`, `Sql`, `ContainerRegistry`, `KeyVault`, `Network`, `OperationalInsights`, `Insights`, `CognitiveServices`, `Search`, `DocumentDB`, `Storage`, `Fabric`, `App`.

**Phase 2 — Infra (from any az-cli workstation)**
```powershell
./scripts/deploy_bike_ops_secure.ps1 -WhatIfOnly       # preview
./scripts/deploy_bike_ops_secure.ps1                   # deploy
```
Outputs: `acrLoginServer`, `sqlServerFqdn`, `fabricCapacityId`, `privateApiFqdn`, `privateMcpFqdn`, `privateFabricMcpFqdn`.

**Phase 3 — App + data (from a jumpbox inside the operations VNet)**
1. Seed OLTP databases.
2. Run `scripts/provision_fabric_workspace.py` to create workspace, 4 lakehouses, gold warehouse, MPE to Azure SQL.
3. Approve the MPE on the SQL server (SQL admin).
4. Run the three Fabric assets (notebooks + warehouse SQL) to land bronze → silver → gold.
5. Build & push the container to ACR; `kubectl apply -k deploy/k8s/`.
6. Wire the Foundry agent tools to the private MCP FQDNs.

---

## Repository Layout

```
infra/bicep/bike-ops-secure/   # Bicep modules + deploy script
src/agents/                    # master + specialist agent definitions
src/mcp/                       # OLTP and Fabric MCP servers
src/api/                       # FastAPI app
src/data/                      # Fabric / SQL metadata
fabric/                        # notebooks + warehouse SQL + provisioning
deploy/k8s/                    # private-LB manifests, WI service account
scripts/                       # deploy + provisioning + diagnostics
docs/                          # architecture, deployment, security docs
```

---

## Status & Scope

This is a **reference implementation**, not a managed product. It is intended to be forked into a customer landing zone and adapted. Things you will customize:

- Subnet CIDRs and DNS forwarder topology to match your hub.
- Firewall allowlist if you need additional egress (e.g. private package mirror).
- SQL schema and Fabric ETL to match your real OLTP source.
- Agent prompts and tool allowlists to match your domain.
- Quotas (Fabric SKU, gpt-4o TPM, AKS vCPUs) to match production load.

---

## License

Add your preferred license file before publishing publicly. The code in this repository is provided as-is for reference.
