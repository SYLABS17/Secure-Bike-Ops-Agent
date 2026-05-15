targetScope = 'subscription'

@description('Azure region for the new resource group and all regional resources.')
param location string = 'eastus2'

@description('Name of the new resource group to create for the secure bike operations environment.')
param resourceGroupName string = 'rg-bike-ops-secure'

@description('Short lowercase prefix used in resource names. Keep this globally unique enough for DNS-backed services.')
@minLength(3)
@maxLength(12)
param namePrefix string = 'bikeops'

@description('SQL administrator login used only for bootstrap seeding from inside the private network.')
param sqlAdminLogin string = 'sqladminuser'

@secure()
@description('SQL administrator password used only for bootstrap seeding from inside the private network.')
param sqlAdminPassword string

@description('Optional Kubernetes version. Leave empty to let AKS choose the default supported version.')
param kubernetesVersion string = ''

@description('Object ID of the Entra principal or group that should administer Azure SQL. Leave empty if it will be configured after deployment.')
param sqlAadAdminObjectId string = ''

@description('Display/login name for the Entra SQL administrator when sqlAadAdminObjectId is supplied.')
param sqlAadAdminLogin string = 'sql-aad-admins'

@description('Model deployment name to create in the private Foundry account.')
param foundryModelDeploymentName string = 'gpt-4o'

@description('Foundry model name. Confirm regional capacity before deploying.')
param foundryModelName string = 'gpt-4o'

@description('Foundry model version. Update if your selected region uses a different approved version.')
param foundryModelVersion string = '2024-11-20'

@description('Model deployment SKU. Standard is a conservative default for Azure OpenAI style deployments.')
param foundryModelSkuName string = 'Standard'

@description('Model deployment capacity. Confirm quota before deployment.')
param foundryModelSkuCapacity int = 10

@description('Set to false to skip provisioning the Microsoft Fabric capacity that backs the OLAP layer.')
param deployFabricCapacity bool = true

@description('Fabric capacity SKU. F2 is the smallest production-grade Fabric SKU.')
@allowed([
  'F2'
  'F4'
  'F8'
  'F16'
  'F32'
  'F64'
])
param fabricSkuName string = 'F2'

@description('Object IDs (or UPNs) of the Entra principals or groups that will administer the Fabric capacity. Required when deployFabricCapacity is true.')
param fabricCapacityAdmins array = []

@description('Tags applied to all resources.')
param tags object = {
  workload: 'bike-ops-rca'
  environment: 'secure-greenfield'
  dataClassification: 'synthetic'
}

resource rg 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: resourceGroupName
  location: location
  tags: tags
}

module secureBikeOps './secure-bike-ops.bicep' = {
  name: 'bike-ops-secure-${uniqueString(subscription().id, resourceGroupName)}'
  scope: rg
  params: {
    location: location
    namePrefix: namePrefix
    sqlAdminLogin: sqlAdminLogin
    sqlAdminPassword: sqlAdminPassword
    kubernetesVersion: kubernetesVersion
    sqlAadAdminObjectId: sqlAadAdminObjectId
    sqlAadAdminLogin: sqlAadAdminLogin
    foundryModelDeploymentName: foundryModelDeploymentName
    foundryModelName: foundryModelName
    foundryModelVersion: foundryModelVersion
    foundryModelSkuName: foundryModelSkuName
    foundryModelSkuCapacity: foundryModelSkuCapacity
    deployFabricCapacity: deployFabricCapacity
    fabricSkuName: fabricSkuName
    fabricCapacityAdmins: fabricCapacityAdmins
    tags: tags
  }
}

output resourceGroup string = rg.name
output aksClusterName string = secureBikeOps.outputs.aksClusterName
output acrLoginServer string = secureBikeOps.outputs.acrLoginServer
output sqlServerFqdn string = secureBikeOps.outputs.sqlServerFqdn
output sqlDatabaseNames array = secureBikeOps.outputs.sqlDatabaseNames
output foundryAccountName string = secureBikeOps.outputs.foundryAccountName
output foundryProjectEndpoint string = secureBikeOps.outputs.foundryProjectEndpoint
output privateApiFqdn string = secureBikeOps.outputs.privateApiFqdn
output privateMcpFqdn string = secureBikeOps.outputs.privateMcpFqdn
output privateFabricMcpFqdn string = secureBikeOps.outputs.privateFabricMcpFqdn
output fabricCapacityName string = secureBikeOps.outputs.fabricCapacityName
output fabricCapacityId string = secureBikeOps.outputs.fabricCapacityId
output fabricCapacitySku string = secureBikeOps.outputs.fabricCapacitySku
