"""FastAPI entry point for the private bike operations RCA API."""

from __future__ import annotations

import os
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from src.agents.bike_ops_agents import BikeOperationsMasterAgent
from src.data.bike_ops_metadata import BIKE_OPS_DOMAINS, database_names


class InvestigationRequest(BaseModel):
    question: str = Field(..., min_length=5, max_length=2000)
    requested_domains: list[str] | None = Field(
        default=None,
        description="Optional explicit domains: parts, production, logistics, sales.",
    )
    include_query_templates: bool = True


class InvestigationResponse(BaseModel):
    plan: dict[str, Any]
    query_templates: dict[str, list[str]] | None = None


def create_app() -> FastAPI:
    private_mcp_endpoint = os.getenv("BIKE_OPS_MCP_ENDPOINT", "https://sql-mcp.bikeops.internal/mcp")
    private_fabric_mcp_endpoint = os.getenv(
        "BIKE_OPS_FABRIC_MCP_ENDPOINT", "https://fabric-mcp.bikeops.internal/mcp"
    )
    master_agent = BikeOperationsMasterAgent(
        private_mcp_endpoint=private_mcp_endpoint,
        private_fabric_mcp_endpoint=private_fabric_mcp_endpoint,
    )

    app = FastAPI(
        title="Bike Operations Enterprise RCA API",
        version="0.1.0",
        docs_url="/docs" if os.getenv("ENABLE_PUBLIC_DOCS", "false").lower() == "true" else None,
        redoc_url=None,
    )

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/architecture")
    def architecture() -> dict[str, Any]:
        return master_agent.architecture()

    @app.get("/domains")
    def domains() -> dict[str, Any]:
        return {
            "databases": database_names(),
            "domains": master_agent.architecture()["business_units"],
        }

    @app.post("/investigations", response_model=InvestigationResponse)
    def create_investigation(request: InvestigationRequest) -> InvestigationResponse:
        try:
            plan = master_agent.create_plan(
                question=request.question,
                requested_domains=request.requested_domains,
            ).to_dict()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        templates = None
        if request.include_query_templates:
            templates = _query_templates(plan["selected_domains"])

        return InvestigationResponse(plan=plan, query_templates=templates)

    return app


def _query_templates(selected_domains: list[str]) -> dict[str, list[str]]:
    templates: dict[str, list[str]] = {}
    for domain_key in selected_domains:
        domain = BIKE_OPS_DOMAINS[domain_key]
        metric_columns = ", ".join(domain.primary_metrics)
        templates[domain_key] = [
            f"SELECT TOP (50) * FROM dbo.{domain.owned_tables[0]} ORDER BY 1 DESC",
            f"SELECT {metric_columns} FROM dbo.domain_kpi_snapshot WHERE snapshot_month >= DATEADD(month, -6, SYSUTCDATETIME())",
        ]
    return templates


app = create_app()