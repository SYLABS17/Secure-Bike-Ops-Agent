"""Synthetic bike operations domain metadata."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BikeOpsDomain:
    key: str
    display_name: str
    database: str
    owner: str
    description: str
    owned_tables: tuple[str, ...]
    primary_metrics: tuple[str, ...]
    handoff_triggers: tuple[str, ...]


MASTER_DATABASE = "bikeops_master"

BIKE_OPS_DOMAINS: dict[str, BikeOpsDomain] = {
    "parts": BikeOpsDomain(
        key="parts",
        display_name="Parts and Supplier Operations",
        database="bikeops_parts",
        owner="Parts Business Unit",
        description="Supplier reliability, component inventory, part quality, and purchase order flow.",
        owned_tables=(
            "suppliers",
            "part_catalog",
            "inventory_positions",
            "purchase_orders",
            "quality_incidents",
        ),
        primary_metrics=(
            "supplier_otd_pct",
            "days_of_supply",
            "backordered_units",
            "defect_ppm",
        ),
        handoff_triggers=(
            "part shortage",
            "supplier delay",
            "component quality issue",
            "inventory risk",
        ),
    ),
    "production": BikeOpsDomain(
        key="production",
        display_name="Bike Production Operations",
        database="bikeops_production",
        owner="Production Business Unit",
        description="Plant output, work-center throughput, downtime, scrap, and build-plan attainment.",
        owned_tables=(
            "plants",
            "work_centers",
            "production_orders",
            "bike_builds",
            "line_downtime_events",
        ),
        primary_metrics=(
            "plan_attainment_pct",
            "units_completed",
            "scrap_rate_pct",
            "downtime_minutes",
        ),
        handoff_triggers=(
            "line stoppage",
            "throughput miss",
            "scrap spike",
            "build-plan variance",
        ),
    ),
    "logistics": BikeOpsDomain(
        key="logistics",
        display_name="Dealer Logistics and Delivery",
        database="bikeops_logistics",
        owner="Logistics Business Unit",
        description="Finished-goods movement, carrier performance, delivery exceptions, and dealer service levels.",
        owned_tables=(
            "dealers",
            "distribution_centers",
            "shipments",
            "carrier_events",
            "delivery_exceptions",
        ),
        primary_metrics=(
            "dealer_otif_pct",
            "late_shipments",
            "transit_days",
            "freight_cost_per_bike",
        ),
        handoff_triggers=(
            "late dealer delivery",
            "carrier miss",
            "warehouse backlog",
            "freight cost spike",
        ),
    ),
    "sales": BikeOpsDomain(
        key="sales",
        display_name="Dealer Sales and Revenue",
        database="bikeops_sales",
        owner="Sales Business Unit",
        description="Dealer demand, order intake, sell-through, revenue, discounts, and product mix.",
        owned_tables=(
            "dealers",
            "bike_models",
            "dealer_orders",
            "monthly_sales",
            "promotions",
        ),
        primary_metrics=(
            "net_revenue",
            "gross_margin_pct",
            "dealer_order_fill_rate",
            "discount_rate_pct",
        ),
        handoff_triggers=(
            "revenue decline",
            "dealer order decline",
            "margin erosion",
            "mix shift",
        ),
    ),
}

DOMAIN_SEQUENCE = ("parts", "production", "logistics", "sales")

KEYWORD_TO_DOMAIN = {
    "part": "parts",
    "parts": "parts",
    "supplier": "parts",
    "component": "parts",
    "inventory": "parts",
    "quality": "parts",
    "plant": "production",
    "production": "production",
    "build": "production",
    "assembly": "production",
    "downtime": "production",
    "scrap": "production",
    "logistics": "logistics",
    "shipment": "logistics",
    "delivery": "logistics",
    "dealer delivery": "logistics",
    "carrier": "logistics",
    "warehouse": "logistics",
    "sales": "sales",
    "revenue": "sales",
    "margin": "sales",
    "dealer": "sales",
    "orders": "sales",
    "discount": "sales",
}


def ordered_domains(domain_keys: set[str] | list[str] | tuple[str, ...]) -> list[BikeOpsDomain]:
    selected = set(domain_keys)
    return [BIKE_OPS_DOMAINS[key] for key in DOMAIN_SEQUENCE if key in selected]


def infer_domains(question: str) -> list[BikeOpsDomain]:
    normalized = question.lower()
    matches = {
        domain_key
        for keyword, domain_key in KEYWORD_TO_DOMAIN.items()
        if keyword in normalized
    }

    if "end to end" in normalized or "enterprise" in normalized or "operation" in normalized:
        matches.update(DOMAIN_SEQUENCE)

    if "sales" in matches or "revenue" in normalized or "dealer" in normalized:
        matches.update(("logistics", "production", "parts"))
    elif "logistics" in matches:
        matches.update(("production", "parts"))
    elif "production" in matches:
        matches.add("parts")

    if not matches:
        matches.update(DOMAIN_SEQUENCE)

    return ordered_domains(matches)


def database_names() -> dict[str, str]:
    return {key: domain.database for key, domain in BIKE_OPS_DOMAINS.items()} | {"master": MASTER_DATABASE}