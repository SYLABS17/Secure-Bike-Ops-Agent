targetScope = 'resourceGroup'

@description('Azure region for the Microsoft Fabric capacity.')
param location string = resourceGroup().location

@description('Name of the Fabric capacity. Must be globally unique within the tenant.')
param fabricCapacityName string

@description('Fabric capacity SKU. F2 is the smallest production-grade Fabric SKU and supports all OneLake, Lakehouse, Warehouse, Notebook, and Pipeline workloads.')
@allowed([
  'F2'
  'F4'
  'F8'
  'F16'
  'F32'
  'F64'
])
param fabricSkuName string = 'F2'

@description('Object IDs (or UPNs) of the Entra principals or groups that will be Fabric capacity admins. Must contain at least one Fabric admin.')
param fabricCapacityAdmins array

@description('Tags applied to the Fabric capacity.')
param tags object = {}

resource fabricCapacity 'Microsoft.Fabric/capacities@2023-11-01' = {
  name: fabricCapacityName
  location: location
  tags: tags
  sku: {
    name: fabricSkuName
    tier: 'Fabric'
  }
  properties: {
    administration: {
      members: fabricCapacityAdmins
    }
  }
}

output fabricCapacityId string = fabricCapacity.id
output fabricCapacityName string = fabricCapacity.name
output fabricCapacitySku string = fabricCapacity.sku.name
