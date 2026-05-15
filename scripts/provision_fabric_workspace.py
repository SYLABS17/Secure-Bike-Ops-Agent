"""Provision the bike operations Microsoft Fabric workspace from inside the private VNet.

This script must run from a host that already has private connectivity to:

* api.fabric.microsoft.com (Fabric REST API, reached over Fabric tenant private link)
* The Azure SQL private endpoint (so the managed private endpoint approval step
  can reference it by ARM resource id).

It performs the following idempotent steps:

1. Authenticate with Entra ID using ``DefaultAzureCredential`` (works with managed
   identity on AKS, az cli on a jumpbox, or a service principal).
2. Create the Fabric workspace ``bike-ops-analytics`` and bind it to the Fabric
   capacity provisioned by the Bicep deployment.
3. Create one Lakehouse per business-unit domain (parts, production, logistics,
   sales) plus the curated gold Warehouse.
4. Request a managed private endpoint from the Fabric workspace to the Azure
   SQL server holding the OLTP databases. The Azure SQL admin must approve the
   PE on the SQL server side before the OLTP -> Lakehouse mirroring notebooks
   can run.

The script never opens a public network path to Azure SQL or Fabric.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from typing import Any

import requests
from azure.identity import DefaultAzureCredential

from src.data.fabric_metadata import (
    FABRIC_GOLD_WAREHOUSE_NAME,
    FABRIC_LAKEHOUSES,
    FABRIC_WORKSPACE_NAME,
)


FABRIC_API_BASE = "https://api.fabric.microsoft.com/v1"
FABRIC_SCOPE = "https://api.fabric.microsoft.com/.default"


def _token() -> str:
    credential = DefaultAzureCredential()
    return credential.get_token(FABRIC_SCOPE).token


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def _request(method: str, url: str, token: str, payload: dict[str, Any] | None = None) -> requests.Response:
    response = requests.request(method, url, headers=_headers(token), json=payload, timeout=60)
    if response.status_code >= 400:
        raise RuntimeError(f"Fabric API {method} {url} failed: {response.status_code} {response.text}")
    return response


def _get_workspace_id(token: str, workspace_name: str) -> str | None:
    response = _request("GET", f"{FABRIC_API_BASE}/workspaces", token)
    for workspace in response.json().get("value", []):
        if workspace.get("displayName") == workspace_name:
            return workspace.get("id")
    return None


def ensure_workspace(token: str, capacity_id: str) -> str:
    workspace_id = _get_workspace_id(token, FABRIC_WORKSPACE_NAME)
    if workspace_id:
        print(f"Workspace already exists: {FABRIC_WORKSPACE_NAME} ({workspace_id})")
        return workspace_id

    payload = {
        "displayName": FABRIC_WORKSPACE_NAME,
        "description": "Bike operations analytics workspace bound to private Fabric capacity.",
        "capacityId": capacity_id,
    }
    response = _request("POST", f"{FABRIC_API_BASE}/workspaces", token, payload=payload)
    workspace_id = response.json().get("id")
    if not workspace_id:
        raise RuntimeError(f"Workspace create did not return id: {response.text}")
    print(f"Created workspace {FABRIC_WORKSPACE_NAME} -> {workspace_id}")
    return workspace_id


def _list_items(token: str, workspace_id: str, item_type: str) -> list[dict[str, Any]]:
    response = _request(
        "GET", f"{FABRIC_API_BASE}/workspaces/{workspace_id}/items?type={item_type}", token
    )
    return response.json().get("value", [])


def ensure_lakehouse(token: str, workspace_id: str, lakehouse_name: str) -> str:
    for item in _list_items(token, workspace_id, "Lakehouse"):
        if item.get("displayName") == lakehouse_name:
            print(f"Lakehouse already exists: {lakehouse_name}")
            return item["id"]
    payload = {"displayName": lakehouse_name, "type": "Lakehouse"}
    response = _request(
        "POST", f"{FABRIC_API_BASE}/workspaces/{workspace_id}/items", token, payload=payload
    )
    item_id = response.json().get("id")
    print(f"Created lakehouse {lakehouse_name} -> {item_id}")
    return item_id


def ensure_warehouse(token: str, workspace_id: str, warehouse_name: str) -> str:
    for item in _list_items(token, workspace_id, "Warehouse"):
        if item.get("displayName") == warehouse_name:
            print(f"Warehouse already exists: {warehouse_name}")
            return item["id"]
    payload = {"displayName": warehouse_name, "type": "Warehouse"}
    response = _request(
        "POST", f"{FABRIC_API_BASE}/workspaces/{workspace_id}/items", token, payload=payload
    )
    item_id = response.json().get("id")
    print(f"Created warehouse {warehouse_name} -> {item_id}")
    return item_id


def request_managed_private_endpoint(
    token: str,
    workspace_id: str,
    sql_server_resource_id: str,
    sql_server_fqdn: str,
) -> None:
    """Request a Fabric managed private endpoint to the Azure SQL server.

    The request is submitted from Fabric. An Azure SQL admin must approve the
    pending private endpoint on the SQL server before connectivity works.
    """
    name = "mpe-bikeops-sql"
    list_url = f"{FABRIC_API_BASE}/workspaces/{workspace_id}/managedPrivateEndpoints"
    existing = _request("GET", list_url, token).json().get("value", [])
    if any(item.get("name") == name for item in existing):
        print(f"Managed private endpoint already requested: {name}")
        return
    payload = {
        "name": name,
        "targetPrivateLinkResourceId": sql_server_resource_id,
        "targetSubresourceType": "sqlServer",
        "requestMessage": f"Bike ops Fabric workspace -> Azure SQL {sql_server_fqdn}",
    }
    _request("POST", list_url, token, payload=payload)
    print(f"Requested managed private endpoint {name} -> {sql_server_fqdn}; awaiting Azure SQL admin approval.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Provision the bike ops Fabric workspace.")
    parser.add_argument("--capacity-id", required=True, help="Fabric capacity ARM resource id.")
    parser.add_argument(
        "--sql-server-resource-id",
        required=True,
        help="Azure SQL server ARM resource id for the OLTP databases.",
    )
    parser.add_argument(
        "--sql-server-fqdn",
        required=True,
        help="Azure SQL server FQDN, used in the PE request message.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    token = _token()
    workspace_id = ensure_workspace(token, capacity_id=args.capacity_id)

    for lakehouse in FABRIC_LAKEHOUSES.values():
        ensure_lakehouse(token, workspace_id, lakehouse.lakehouse_name)
        # Small back-off so the workspace settles between creates.
        time.sleep(2)

    ensure_warehouse(token, workspace_id, FABRIC_GOLD_WAREHOUSE_NAME)
    request_managed_private_endpoint(
        token,
        workspace_id,
        sql_server_resource_id=args.sql_server_resource_id,
        sql_server_fqdn=args.sql_server_fqdn,
    )
    print(json.dumps({"workspace_id": workspace_id}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
