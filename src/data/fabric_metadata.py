"""Microsoft Fabric workspace metadata for the bike operations OLAP layer.

OLTP stays in Azure SQL (one database per business unit). The OLAP layer lives
in a Microsoft Fabric workspace bound to a private Fabric capacity:

* Each business-unit domain has a Fabric Lakehouse with bronze and silver Delta
  tables in OneLake.
* A single curated Warehouse (gold) holds the cross-domain RCA semantic model.
* Fabric notebooks (PySpark) and pipelines move data OLTP -> bronze -> silver -> gold.
* Foundry agents read OLAP through the Lakehouse and Warehouse SQL analytics
  endpoints over Fabric private link.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.data.bike_ops_metadata import BIKE_OPS_DOMAINS, BikeOpsDomain


FABRIC_WORKSPACE_NAME = "bike-ops-analytics"
FABRIC_GOLD_WAREHOUSE_NAME = "bikeops_gold"


@dataclass(frozen=True)
class FabricLakehouse:
    domain_key: str
    lakehouse_name: str
    bronze_tables: tuple[str, ...]
    silver_tables: tuple[str, ...]
    sql_endpoint_database: str

    @property
    def display_name(self) -> str:
        return BIKE_OPS_DOMAINS[self.domain_key].display_name


def _build_lakehouse(domain: BikeOpsDomain) -> FabricLakehouse:
    bronze = tuple(f"bronze_{table}" for table in domain.owned_tables)
    silver = tuple(f"silver_{table}" for table in domain.owned_tables)
    name = f"lh_bikeops_{domain.key}"
    return FabricLakehouse(
        domain_key=domain.key,
        lakehouse_name=name,
        bronze_tables=bronze,
        silver_tables=silver,
        sql_endpoint_database=name,
    )


FABRIC_LAKEHOUSES: dict[str, FabricLakehouse] = {
    domain.key: _build_lakehouse(domain) for domain in BIKE_OPS_DOMAINS.values()
}


GOLD_WAREHOUSE_TABLES: tuple[str, ...] = (
    "dim_date",
    "dim_dealer",
    "dim_bike_model",
    "dim_supplier",
    "dim_plant",
    "fact_parts_inventory_daily",
    "fact_production_daily",
    "fact_logistics_shipment_daily",
    "fact_sales_daily",
    "fact_enterprise_kpi_daily",
)


def lakehouse_for(domain_key: str) -> FabricLakehouse:
    try:
        return FABRIC_LAKEHOUSES[domain_key]
    except KeyError as exc:
        allowed = ", ".join(FABRIC_LAKEHOUSES)
        raise ValueError(f"Unknown Fabric lakehouse domain '{domain_key}'. Allowed: {allowed}") from exc


def lakehouse_names() -> dict[str, str]:
    return {key: lh.lakehouse_name for key, lh in FABRIC_LAKEHOUSES.items()}


def fabric_summary() -> dict[str, object]:
    return {
        "workspace": FABRIC_WORKSPACE_NAME,
        "gold_warehouse": FABRIC_GOLD_WAREHOUSE_NAME,
        "gold_warehouse_tables": list(GOLD_WAREHOUSE_TABLES),
        "lakehouses": [
            {
                "domain": lh.domain_key,
                "lakehouse_name": lh.lakehouse_name,
                "bronze_tables": list(lh.bronze_tables),
                "silver_tables": list(lh.silver_tables),
                "sql_endpoint_database": lh.sql_endpoint_database,
            }
            for lh in FABRIC_LAKEHOUSES.values()
        ],
    }
