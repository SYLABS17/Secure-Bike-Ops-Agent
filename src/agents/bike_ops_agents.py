"""Enterprise bike operations master-agent handoff model."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from src.data.bike_ops_metadata import BIKE_OPS_DOMAINS, MASTER_DATABASE, BikeOpsDomain, infer_domains
from src.data.fabric_metadata import (
    FABRIC_GOLD_WAREHOUSE_NAME,
    FABRIC_WORKSPACE_NAME,
    fabric_summary,
    lakehouse_for,
)


@dataclass(frozen=True)
class AgentHandoff:
    sequence: int
    from_agent: str
    to_agent: str
    business_unit: str
    database: str
    reason: str
    expected_evidence: tuple[str, ...]
    private_tool_endpoint: str
    fabric_lakehouse: str
    fabric_sql_endpoint_database: str
    fabric_warehouse: str
    private_fabric_mcp_endpoint: str


@dataclass(frozen=True)
class BikeOpsInvestigationPlan:
    investigation_id: str
    created_at: str
    question: str
    master_agent: str
    master_database: str
    selected_domains: tuple[str, ...]
    handoffs: tuple[AgentHandoff, ...]
    data_boundary: str
    graph_next_phase: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["handoffs"] = [asdict(handoff) for handoff in self.handoffs]
        return payload


class BikeOperationsMasterAgent:
    """Routes enterprise operations questions to business-unit specialist agents."""

    def __init__(
        self,
        private_mcp_endpoint: str = "https://sql-mcp.bikeops.internal/mcp",
        private_fabric_mcp_endpoint: str = "https://fabric-mcp.bikeops.internal/mcp",
    ):
        self.name = "BikeOpsEnterpriseMasterAgent"
        self.private_mcp_endpoint = private_mcp_endpoint.rstrip("/")
        self.private_fabric_mcp_endpoint = private_fabric_mcp_endpoint.rstrip("/")

    def create_plan(
        self,
        question: str,
        requested_domains: list[str] | None = None,
    ) -> BikeOpsInvestigationPlan:
        domains = self._resolve_domains(question, requested_domains)
        handoffs = tuple(
            self._handoff_for_domain(index=index + 1, domain=domain, question=question)
            for index, domain in enumerate(domains)
        )

        return BikeOpsInvestigationPlan(
            investigation_id=str(uuid4()),
            created_at=datetime.now(timezone.utc).isoformat(),
            question=question,
            master_agent=self.name,
            master_database=MASTER_DATABASE,
            selected_domains=tuple(domain.key for domain in domains),
            handoffs=handoffs,
            data_boundary=(
                "All domain agents use private MCP/OpenAPI endpoints over peered VNets. "
                "No public endpoint tools are part of the handoff path."
            ),
            graph_next_phase=(
                "Reserve graph memory for phase 2: Cosmos DB Gremlin with private endpoint "
                "or Neo4j on AKS with internal load balancer and private persistent volumes."
            ),
        )

    def architecture(self) -> dict[str, Any]:
        return {
            "master_agent": self.name,
            "handoff_style": "centralized-master-with-business-unit-specialists",
            "master_database": MASTER_DATABASE,
            "private_mcp_endpoint": self.private_mcp_endpoint,
            "private_fabric_mcp_endpoint": self.private_fabric_mcp_endpoint,
            "oltp": {
                "engine": "Azure SQL Database (PaaS)",
                "databases": {key: domain.database for key, domain in BIKE_OPS_DOMAINS.items()} | {"master": MASTER_DATABASE},
                "access_path": "AKS pod -> Azure SQL private endpoint",
            },
            "olap": {
                "engine": "Microsoft Fabric (OneLake Lakehouse + Warehouse)",
                "workspace": FABRIC_WORKSPACE_NAME,
                "gold_warehouse": FABRIC_GOLD_WAREHOUSE_NAME,
                "summary": fabric_summary(),
                "access_path": "AKS pod -> Fabric private link -> Lakehouse / Warehouse SQL endpoint",
            },
            "business_units": [self._domain_summary(domain) for domain in BIKE_OPS_DOMAINS.values()],
            "blocked_public_tools": ["bing_grounding", "websearch", "sharepoint_grounding", "browser_automation"],
        }

    def _resolve_domains(
        self,
        question: str,
        requested_domains: list[str] | None,
    ) -> list[BikeOpsDomain]:
        if not requested_domains:
            return infer_domains(question)

        unknown = sorted(set(requested_domains) - set(BIKE_OPS_DOMAINS))
        if unknown:
            raise ValueError(f"Unknown bike operations domains: {', '.join(unknown)}")

        inferred_keys = [domain.key for domain in infer_domains(question)]
        merged = list(dict.fromkeys([*requested_domains, *inferred_keys]))
        return [BIKE_OPS_DOMAINS[key] for key in ("parts", "production", "logistics", "sales") if key in merged]

    def _handoff_for_domain(self, index: int, domain: BikeOpsDomain, question: str) -> AgentHandoff:
        reason = self._reason_for_domain(domain, question)
        lh = lakehouse_for(domain.key)
        return AgentHandoff(
            sequence=index,
            from_agent=self.name,
            to_agent=f"BikeOps{domain.key.title()}Agent",
            business_unit=domain.owner,
            database=domain.database,
            reason=reason,
            expected_evidence=domain.primary_metrics,
            private_tool_endpoint=f"{self.private_mcp_endpoint}/domains/{domain.key}",
            fabric_lakehouse=lh.lakehouse_name,
            fabric_sql_endpoint_database=lh.sql_endpoint_database,
            fabric_warehouse=FABRIC_GOLD_WAREHOUSE_NAME,
            private_fabric_mcp_endpoint=f"{self.private_fabric_mcp_endpoint}/lakehouses/{domain.key}",
        )

    def _reason_for_domain(self, domain: BikeOpsDomain, question: str) -> str:
        normalized = question.lower()
        trigger_hits = [trigger for trigger in domain.handoff_triggers if trigger in normalized]
        if trigger_hits:
            return f"Question matched domain trigger(s): {', '.join(trigger_hits)}."
        return domain.description

    def _domain_summary(self, domain: BikeOpsDomain) -> dict[str, Any]:
        lh = lakehouse_for(domain.key)
        return {
            "key": domain.key,
            "display_name": domain.display_name,
            "owner": domain.owner,
            "database": domain.database,
            "owned_tables": list(domain.owned_tables),
            "primary_metrics": list(domain.primary_metrics),
            "fabric_lakehouse": lh.lakehouse_name,
            "fabric_sql_endpoint_database": lh.sql_endpoint_database,
        }