targetScope = 'resourceGroup'

@description('Azure region for regional resources.')
param location string = resourceGroup().location

@description('Short lowercase prefix used in resource names.')
param namePrefix string

@description('SQL administrator login used only for bootstrap seeding from inside the private network.')
param sqlAdminLogin string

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

@description('Set to true to provision a Microsoft Fabric capacity in the same resource group for the OLAP layer (Lakehouse, Warehouse, notebooks, pipelines).')
param deployFabricCapacity bool = true

@description('Fabric capacity SKU. F2 is the smallest production-grade SKU.')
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
param tags object = {}

var normalizedPrefix = toLower(replace(namePrefix, '-', ''))
var uniqueSuffix = toLower(uniqueString(resourceGroup().id, normalizedPrefix))
var baseName = toLower('${normalizedPrefix}-${uniqueSuffix}')
var compactBaseName = take('${normalizedPrefix}${uniqueSuffix}', 18)

var opsVnetName = '${baseName}-ops-vnet'
var foundryVnetName = '${baseName}-foundry-vnet'
var opsVnetCidr = '10.40.0.0/16'
var foundryVnetCidr = '10.41.0.0/16'
var aksSubnetName = 'aks-system'
var opsPrivateEndpointSubnetName = 'private-endpoints'
var firewallSubnetName = 'AzureFirewallSubnet'
var foundryAgentSubnetName = 'agent-runtime'
var foundryPrivateEndpointSubnetName = 'private-endpoints'
var firewallPrivateIp = '10.40.255.4'
var apiPrivateIp = '10.40.0.50'
var mcpPrivateIp = '10.40.0.51'
var fabricMcpPrivateIp = '10.40.0.52'
var entraLoginFqdn = replace(replace(environment().authentication.loginEndpoint, 'https://', ''), '/', '')
var resourceManagerFqdn = replace(replace(environment().resourceManager, 'https://', ''), '/', '')
var blobStorageFqdn = 'blob.${environment().suffixes.storage}'
var sqlPrivateDnsZoneName = 'privatelink${environment().suffixes.sqlServerHostname}'
var blobPrivateDnsZoneName = 'privatelink.${blobStorageFqdn}'

var acrName = take('${compactBaseName}acr', 50)
var aksName = '${baseName}-aks'
var sqlServerName = take('${baseName}-sql', 63)
var keyVaultName = take('${compactBaseName}-kv', 24)
var foundryName = take('${baseName}-foundry', 64)
var foundryProjectName = 'bike-ops-project'
var storageName = take('${compactBaseName}st', 24)
var searchName = take('${baseName}-srch', 60)
var cosmosName = take('${baseName}-cosmos', 44)
var logAnalyticsName = '${baseName}-law'
var appInsightsName = '${baseName}-appi'
var apiIdentityName = '${baseName}-api-mi'
var fabricCapacityName = take(replace('${normalizedPrefix}${uniqueSuffix}fab', '-', ''), 63)

var sqlDatabaseNames = [
  'bikeops_master'
  'bikeops_parts'
  'bikeops_production'
  'bikeops_logistics'
  'bikeops_sales'
]

var acrPullRoleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d')
var networkContributorRoleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '4d97b98b-1d4f-4787-a291-c67834d212e7')
var storageBlobDataContributorRoleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'ba92f5b4-2d11-453d-a403-e96b0029c9fe')
var searchIndexDataContributorRoleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '8ebe5a00-799e-43f5-93ac-243d3dce84a7')
var searchServiceContributorRoleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7ca78c08-252a-4471-8644-bb5ff32d4ba0')
var keyVaultSecretsUserRoleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '4633458b-17de-408a-b874-0445c86b69e6')

resource workloadRouteTable 'Microsoft.Network/routeTables@2024-05-01' = {
  name: '${baseName}-workload-rt'
  location: location
  tags: tags
  properties: {
    disableBgpRoutePropagation: false
    routes: [
      {
        name: 'default-egress-to-azure-firewall'
        properties: {
          addressPrefix: '0.0.0.0/0'
          nextHopType: 'VirtualAppliance'
          nextHopIpAddress: firewallPrivateIp
        }
      }
    ]
  }
}

resource aksNsg 'Microsoft.Network/networkSecurityGroups@2024-05-01' = {
  name: '${baseName}-aks-nsg'
  location: location
  tags: tags
  properties: {
    securityRules: [
      {
        name: 'AllowVnetInbound'
        properties: {
          priority: 100
          direction: 'Inbound'
          access: 'Allow'
          protocol: '*'
          sourcePortRange: '*'
          destinationPortRange: '*'
          sourceAddressPrefix: 'VirtualNetwork'
          destinationAddressPrefix: 'VirtualNetwork'
        }
      }
    ]
  }
}

resource opsVnet 'Microsoft.Network/virtualNetworks@2024-05-01' = {
  name: opsVnetName
  location: location
  tags: tags
  properties: {
    addressSpace: {
      addressPrefixes: [
        opsVnetCidr
      ]
    }
    subnets: [
      {
        name: aksSubnetName
        properties: {
          addressPrefix: '10.40.0.0/20'
          networkSecurityGroup: {
            id: aksNsg.id
          }
          routeTable: {
            id: workloadRouteTable.id
          }
        }
      }
      {
        name: opsPrivateEndpointSubnetName
        properties: {
          addressPrefix: '10.40.16.0/24'
          privateEndpointNetworkPolicies: 'Disabled'
        }
      }
      {
        name: firewallSubnetName
        properties: {
          addressPrefix: '10.40.255.0/26'
        }
      }
    ]
  }
}

resource foundryVnet 'Microsoft.Network/virtualNetworks@2024-05-01' = {
  name: foundryVnetName
  location: location
  tags: tags
  properties: {
    addressSpace: {
      addressPrefixes: [
        foundryVnetCidr
      ]
    }
    subnets: [
      {
        name: foundryAgentSubnetName
        properties: {
          addressPrefix: '10.41.0.0/24'
          delegations: [
            {
              name: 'delegation-to-container-app-environments'
              properties: {
                serviceName: 'Microsoft.App/environments'
              }
            }
          ]
        }
      }
      {
        name: foundryPrivateEndpointSubnetName
        properties: {
          addressPrefix: '10.41.1.0/24'
          privateEndpointNetworkPolicies: 'Disabled'
        }
      }
    ]
  }
}

resource opsToFoundryPeering 'Microsoft.Network/virtualNetworks/virtualNetworkPeerings@2024-05-01' = {
  parent: opsVnet
  name: 'to-${foundryVnetName}'
  properties: {
    allowVirtualNetworkAccess: true
    allowForwardedTraffic: true
    allowGatewayTransit: false
    useRemoteGateways: false
    remoteVirtualNetwork: {
      id: foundryVnet.id
    }
  }
}

resource foundryToOpsPeering 'Microsoft.Network/virtualNetworks/virtualNetworkPeerings@2024-05-01' = {
  parent: foundryVnet
  name: 'to-${opsVnetName}'
  properties: {
    allowVirtualNetworkAccess: true
    allowForwardedTraffic: true
    allowGatewayTransit: false
    useRemoteGateways: false
    remoteVirtualNetwork: {
      id: opsVnet.id
    }
  }
}

resource firewallPip 'Microsoft.Network/publicIPAddresses@2024-05-01' = {
  name: '${baseName}-azfw-pip'
  location: location
  tags: tags
  sku: {
    name: 'Standard'
    tier: 'Regional'
  }
  properties: {
    publicIPAllocationMethod: 'Static'
  }
}

resource firewallPolicy 'Microsoft.Network/firewallPolicies@2024-05-01' = {
  name: '${baseName}-azfw-policy'
  location: location
  tags: tags
  properties: {
    threatIntelMode: 'Alert'
    dnsSettings: {
      enableProxy: true
    }
  }
}

resource firewallRules 'Microsoft.Network/firewallPolicies/ruleCollectionGroups@2024-05-01' = {
  parent: firewallPolicy
  name: 'aks-and-foundry-required-egress'
  properties: {
    priority: 100
    ruleCollections: [
      {
        name: 'allow-required-https-fqdns'
        priority: 100
        ruleCollectionType: 'FirewallPolicyFilterRuleCollection'
        action: {
          type: 'Allow'
        }
        rules: [
          {
            name: 'required-platform-fqdns'
            ruleType: 'ApplicationRule'
            sourceAddresses: [
              opsVnetCidr
              foundryVnetCidr
            ]
            protocols: [
              {
                protocolType: 'Https'
                port: 443
              }
            ]
            targetFqdns: [
              entraLoginFqdn
              '*.${entraLoginFqdn}'
              '*.identity.azure.net'
              resourceManagerFqdn
              'mcr.microsoft.com'
              '*.data.mcr.microsoft.com'
              '*.azurecr.io'
              '*.${blobStorageFqdn}'
              '*.monitor.azure.com'
              'dc.services.visualstudio.com'
              'packages.microsoft.com'
              'acs-mirror.azureedge.net'
            ]
          }
        ]
      }
    ]
  }
}

resource firewall 'Microsoft.Network/azureFirewalls@2024-05-01' = {
  name: '${baseName}-azfw'
  location: location
  tags: tags
  properties: {
    sku: {
      name: 'AZFW_VNet'
      tier: 'Standard'
    }
    firewallPolicy: {
      id: firewallPolicy.id
    }
    ipConfigurations: [
      {
        name: 'configuration'
        properties: {
          subnet: {
            id: resourceId('Microsoft.Network/virtualNetworks/subnets', opsVnet.name, firewallSubnetName)
          }
          publicIPAddress: {
            id: firewallPip.id
          }
        }
      }
    ]
  }
  dependsOn: [
    firewallRules
  ]
}

resource dnsSql 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: sqlPrivateDnsZoneName
  location: 'global'
  tags: tags
}

resource dnsAcr 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.azurecr.io'
  location: 'global'
  tags: tags
}

resource dnsVault 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.vaultcore.azure.net'
  location: 'global'
  tags: tags
}

resource dnsBlob 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: blobPrivateDnsZoneName
  location: 'global'
  tags: tags
}

resource dnsSearch 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.search.windows.net'
  location: 'global'
  tags: tags
}

resource dnsCosmos 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.documents.azure.com'
  location: 'global'
  tags: tags
}

resource dnsCognitive 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.cognitiveservices.azure.com'
  location: 'global'
  tags: tags
}

resource dnsOpenAi 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.openai.azure.com'
  location: 'global'
  tags: tags
}

resource dnsAiServices 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.services.ai.azure.com'
  location: 'global'
  tags: tags
}

resource dnsInternal 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'bikeops.internal'
  location: 'global'
  tags: tags
}

resource sqlDnsOpsLink 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: dnsSql
  name: '${opsVnetName}-link'
  location: 'global'
  properties: {
    registrationEnabled: false
    virtualNetwork: {
      id: opsVnet.id
    }
  }
}

resource acrDnsOpsLink 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: dnsAcr
  name: '${opsVnetName}-link'
  location: 'global'
  properties: {
    registrationEnabled: false
    virtualNetwork: {
      id: opsVnet.id
    }
  }
}

resource vaultDnsOpsLink 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: dnsVault
  name: '${opsVnetName}-link'
  location: 'global'
  properties: {
    registrationEnabled: false
    virtualNetwork: {
      id: opsVnet.id
    }
  }
}

resource blobDnsFoundryLink 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: dnsBlob
  name: '${foundryVnetName}-link'
  location: 'global'
  properties: {
    registrationEnabled: false
    virtualNetwork: {
      id: foundryVnet.id
    }
  }
}

resource searchDnsFoundryLink 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: dnsSearch
  name: '${foundryVnetName}-link'
  location: 'global'
  properties: {
    registrationEnabled: false
    virtualNetwork: {
      id: foundryVnet.id
    }
  }
}

resource cosmosDnsFoundryLink 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: dnsCosmos
  name: '${foundryVnetName}-link'
  location: 'global'
  properties: {
    registrationEnabled: false
    virtualNetwork: {
      id: foundryVnet.id
    }
  }
}

resource cognitiveDnsFoundryLink 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: dnsCognitive
  name: '${foundryVnetName}-link'
  location: 'global'
  properties: {
    registrationEnabled: false
    virtualNetwork: {
      id: foundryVnet.id
    }
  }
}

resource openAiDnsFoundryLink 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: dnsOpenAi
  name: '${foundryVnetName}-link'
  location: 'global'
  properties: {
    registrationEnabled: false
    virtualNetwork: {
      id: foundryVnet.id
    }
  }
}

resource aiServicesDnsFoundryLink 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: dnsAiServices
  name: '${foundryVnetName}-link'
  location: 'global'
  properties: {
    registrationEnabled: false
    virtualNetwork: {
      id: foundryVnet.id
    }
  }
}

resource internalDnsOpsLink 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: dnsInternal
  name: '${opsVnetName}-link'
  location: 'global'
  properties: {
    registrationEnabled: false
    virtualNetwork: {
      id: opsVnet.id
    }
  }
}

resource internalDnsFoundryLink 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: dnsInternal
  name: '${foundryVnetName}-link'
  location: 'global'
  properties: {
    registrationEnabled: false
    virtualNetwork: {
      id: foundryVnet.id
    }
  }
}

resource apiDnsRecord 'Microsoft.Network/privateDnsZones/A@2020-06-01' = {
  parent: dnsInternal
  name: 'api'
  properties: {
    ttl: 300
    aRecords: [
      {
        ipv4Address: apiPrivateIp
      }
    ]
  }
  dependsOn: [
    internalDnsOpsLink
    internalDnsFoundryLink
  ]
}

resource mcpDnsRecord 'Microsoft.Network/privateDnsZones/A@2020-06-01' = {
  parent: dnsInternal
  name: 'sql-mcp'
  properties: {
    ttl: 300
    aRecords: [
      {
        ipv4Address: mcpPrivateIp
      }
    ]
  }
  dependsOn: [
    internalDnsOpsLink
    internalDnsFoundryLink
  ]
}

resource fabricMcpDnsRecord 'Microsoft.Network/privateDnsZones/A@2020-06-01' = {
  parent: dnsInternal
  name: 'fabric-mcp'
  properties: {
    ttl: 300
    aRecords: [
      {
        ipv4Address: fabricMcpPrivateIp
      }
    ]
  }
  dependsOn: [
    internalDnsOpsLink
    internalDnsFoundryLink
  ]
}

resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: logAnalyticsName
  location: location
  tags: tags
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: 30
    publicNetworkAccessForIngestion: 'Disabled'
    publicNetworkAccessForQuery: 'Disabled'
  }
}

resource appInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: appInsightsName
  location: location
  kind: 'web'
  tags: tags
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: logAnalytics.id
    publicNetworkAccessForIngestion: 'Disabled'
    publicNetworkAccessForQuery: 'Disabled'
  }
}

resource acr 'Microsoft.ContainerRegistry/registries@2023-11-01-preview' = {
  name: acrName
  location: location
  tags: tags
  sku: {
    name: 'Premium'
  }
  properties: {
    adminUserEnabled: false
    publicNetworkAccess: 'Disabled'
    networkRuleBypassOptions: 'None'
    networkRuleSet: {
      defaultAction: 'Deny'
    }
    policies: {
      quarantinePolicy: {
        status: 'disabled'
      }
      retentionPolicy: {
        days: 14
        status: 'enabled'
      }
      trustPolicy: {
        status: 'disabled'
        type: 'Notary'
      }
    }
  }
}

resource acrPrivateEndpoint 'Microsoft.Network/privateEndpoints@2024-05-01' = {
  name: '${acr.name}-pe'
  location: location
  tags: tags
  properties: {
    subnet: {
      id: resourceId('Microsoft.Network/virtualNetworks/subnets', opsVnet.name, opsPrivateEndpointSubnetName)
    }
    privateLinkServiceConnections: [
      {
        name: '${acr.name}-connection'
        properties: {
          privateLinkServiceId: acr.id
          groupIds: [
            'registry'
          ]
        }
      }
    ]
  }
  dependsOn: [
    acrDnsOpsLink
  ]
}

resource acrPrivateDnsZoneGroup 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2024-05-01' = {
  parent: acrPrivateEndpoint
  name: 'default'
  properties: {
    privateDnsZoneConfigs: [
      {
        name: 'acr'
        properties: {
          privateDnsZoneId: dnsAcr.id
        }
      }
    ]
  }
}

resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: keyVaultName
  location: location
  tags: tags
  properties: {
    tenantId: tenant().tenantId
    sku: {
      family: 'A'
      name: 'standard'
    }
    enableRbacAuthorization: true
    enabledForDeployment: false
    enabledForDiskEncryption: false
    enabledForTemplateDeployment: true
    publicNetworkAccess: 'Disabled'
    networkAcls: {
      bypass: 'None'
      defaultAction: 'Deny'
    }
    softDeleteRetentionInDays: 90
    enablePurgeProtection: true
  }
}

resource keyVaultPrivateEndpoint 'Microsoft.Network/privateEndpoints@2024-05-01' = {
  name: '${keyVault.name}-pe'
  location: location
  tags: tags
  properties: {
    subnet: {
      id: resourceId('Microsoft.Network/virtualNetworks/subnets', opsVnet.name, opsPrivateEndpointSubnetName)
    }
    privateLinkServiceConnections: [
      {
        name: '${keyVault.name}-connection'
        properties: {
          privateLinkServiceId: keyVault.id
          groupIds: [
            'vault'
          ]
        }
      }
    ]
  }
  dependsOn: [
    vaultDnsOpsLink
  ]
}

resource keyVaultPrivateDnsZoneGroup 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2024-05-01' = {
  parent: keyVaultPrivateEndpoint
  name: 'default'
  properties: {
    privateDnsZoneConfigs: [
      {
        name: 'vault'
        properties: {
          privateDnsZoneId: dnsVault.id
        }
      }
    ]
  }
}

resource apiIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: apiIdentityName
  location: location
  tags: tags
}

resource sqlServer 'Microsoft.Sql/servers@2023-08-01-preview' = {
  name: sqlServerName
  location: location
  tags: tags
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    administratorLogin: sqlAdminLogin
    administratorLoginPassword: sqlAdminPassword
    minimalTlsVersion: '1.2'
    publicNetworkAccess: 'Disabled'
    restrictOutboundNetworkAccess: 'Enabled'
  }
}

resource sqlAadAdmin 'Microsoft.Sql/servers/administrators@2023-08-01-preview' = if (!empty(sqlAadAdminObjectId)) {
  parent: sqlServer
  name: 'ActiveDirectory'
  properties: {
    administratorType: 'ActiveDirectory'
    login: sqlAadAdminLogin
    sid: sqlAadAdminObjectId
    tenantId: tenant().tenantId
  }
}

resource sqlDatabases 'Microsoft.Sql/servers/databases@2023-08-01-preview' = [for dbName in sqlDatabaseNames: {
  parent: sqlServer
  name: dbName
  location: location
  tags: tags
  sku: {
    name: 'Basic'
    tier: 'Basic'
    capacity: 5
  }
  properties: {
    collation: 'SQL_Latin1_General_CP1_CI_AS'
    maxSizeBytes: 2147483648
    readScale: 'Disabled'
    zoneRedundant: false
  }
}]

resource sqlPrivateEndpoint 'Microsoft.Network/privateEndpoints@2024-05-01' = {
  name: '${sqlServer.name}-pe'
  location: location
  tags: tags
  properties: {
    subnet: {
      id: resourceId('Microsoft.Network/virtualNetworks/subnets', opsVnet.name, opsPrivateEndpointSubnetName)
    }
    privateLinkServiceConnections: [
      {
        name: '${sqlServer.name}-connection'
        properties: {
          privateLinkServiceId: sqlServer.id
          groupIds: [
            'sqlServer'
          ]
        }
      }
    ]
  }
  dependsOn: [
    sqlDnsOpsLink
  ]
}

resource sqlPrivateDnsZoneGroup 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2024-05-01' = {
  parent: sqlPrivateEndpoint
  name: 'default'
  properties: {
    privateDnsZoneConfigs: [
      {
        name: 'sql'
        properties: {
          privateDnsZoneId: dnsSql.id
        }
      }
    ]
  }
}

resource aks 'Microsoft.ContainerService/managedClusters@2024-09-01' = {
  name: aksName
  location: location
  tags: tags
  identity: {
    type: 'SystemAssigned'
  }
  sku: {
    name: 'Base'
    tier: 'Standard'
  }
  properties: {
    dnsPrefix: take('${compactBaseName}-aks', 54)
    kubernetesVersion: empty(kubernetesVersion) ? null : kubernetesVersion
    enableRBAC: true
    oidcIssuerProfile: {
      enabled: true
    }
    securityProfile: {
      workloadIdentity: {
        enabled: true
      }
    }
    apiServerAccessProfile: {
      enablePrivateCluster: true
      enablePrivateClusterPublicFQDN: false
    }
    addonProfiles: {
      azureKeyvaultSecretsProvider: {
        enabled: true
        config: {
          enableSecretRotation: 'true'
          rotationPollInterval: '2m'
        }
      }
      omsagent: {
        enabled: true
        config: {
          logAnalyticsWorkspaceResourceID: logAnalytics.id
        }
      }
    }
    agentPoolProfiles: [
      {
        name: 'system'
        mode: 'System'
        count: 3
        vmSize: 'Standard_D4s_v5'
        osType: 'Linux'
        osSKU: 'AzureLinux'
        type: 'VirtualMachineScaleSets'
        availabilityZones: [
          '1'
          '2'
          '3'
        ]
        vnetSubnetID: resourceId('Microsoft.Network/virtualNetworks/subnets', opsVnet.name, aksSubnetName)
        enableAutoScaling: true
        minCount: 3
        maxCount: 6
        maxPods: 60
      }
    ]
    networkProfile: {
      networkPlugin: 'azure'
      networkPolicy: 'azure'
      loadBalancerSku: 'standard'
      outboundType: 'userDefinedRouting'
      serviceCidr: '10.42.0.0/16'
      dnsServiceIP: '10.42.0.10'
    }
  }
  dependsOn: [
    firewall
  ]
}

resource aksNetworkContributor 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(opsVnet.id, aks.id, 'network-contributor')
  scope: opsVnet
  properties: {
    principalId: aks.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: networkContributorRoleId
  }
}

resource aksAcrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(acr.id, aks.id, 'acr-pull')
  scope: acr
  properties: {
    principalId: aks.properties.identityProfile.kubeletidentity.objectId
    principalType: 'ServicePrincipal'
    roleDefinitionId: acrPullRoleId
  }
}

resource apiKvSecretsUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(keyVault.id, apiIdentity.id, 'secrets-user')
  scope: keyVault
  properties: {
    principalId: apiIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: keyVaultSecretsUserRoleId
  }
}

resource apiFederatedCredential 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = {
  parent: apiIdentity
  name: 'bike-ops-api-service-account'
  properties: {
    audiences: [
      'api://AzureADTokenExchange'
    ]
    issuer: aks.properties.oidcIssuerProfile.issuerURL
    subject: 'system:serviceaccount:bike-ops:bike-ops-api'
  }
}

resource foundryStorage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: storageName
  location: location
  tags: tags
  kind: 'StorageV2'
  sku: {
    name: 'Standard_ZRS'
  }
  properties: {
    allowBlobPublicAccess: false
    allowCrossTenantReplication: false
    allowSharedKeyAccess: false
    defaultToOAuthAuthentication: true
    minimumTlsVersion: 'TLS1_2'
    publicNetworkAccess: 'Disabled'
    supportsHttpsTrafficOnly: true
    networkAcls: {
      bypass: 'None'
      defaultAction: 'Deny'
    }
  }
}

resource foundryStorageBlobService 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = {
  parent: foundryStorage
  name: 'default'
  properties: {
    deleteRetentionPolicy: {
      enabled: true
      days: 14
    }
    containerDeleteRetentionPolicy: {
      enabled: true
      days: 14
    }
  }
}

resource foundryStoragePrivateEndpoint 'Microsoft.Network/privateEndpoints@2024-05-01' = {
  name: '${foundryStorage.name}-blob-pe'
  location: location
  tags: tags
  properties: {
    subnet: {
      id: resourceId('Microsoft.Network/virtualNetworks/subnets', foundryVnet.name, foundryPrivateEndpointSubnetName)
    }
    privateLinkServiceConnections: [
      {
        name: '${foundryStorage.name}-blob-connection'
        properties: {
          privateLinkServiceId: foundryStorage.id
          groupIds: [
            'blob'
          ]
        }
      }
    ]
  }
  dependsOn: [
    blobDnsFoundryLink
  ]
}

resource foundryStoragePrivateDnsZoneGroup 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2024-05-01' = {
  parent: foundryStoragePrivateEndpoint
  name: 'default'
  properties: {
    privateDnsZoneConfigs: [
      {
        name: 'blob'
        properties: {
          privateDnsZoneId: dnsBlob.id
        }
      }
    ]
  }
}

resource foundrySearch 'Microsoft.Search/searchServices@2026-03-01-preview' = {
  name: searchName
  location: location
  tags: tags
  identity: {
    type: 'SystemAssigned'
  }
  sku: {
    name: 'standard'
  }
  properties: {
    authOptions: {
      aadOrApiKey: {
        aadAuthFailureMode: 'http401WithBearerChallenge'
      }
    }
    disableLocalAuth: true
    hostingMode: 'Default'
    networkRuleSet: {
      bypass: 'None'
      ipRules: []
    }
    partitionCount: 1
    publicNetworkAccess: 'Disabled'
    replicaCount: 1
    semanticSearch: 'free'
    dataExfiltrationProtections: [
      'BlockAll'
    ]
  }
}

resource foundrySearchPrivateEndpoint 'Microsoft.Network/privateEndpoints@2024-05-01' = {
  name: '${foundrySearch.name}-pe'
  location: location
  tags: tags
  properties: {
    subnet: {
      id: resourceId('Microsoft.Network/virtualNetworks/subnets', foundryVnet.name, foundryPrivateEndpointSubnetName)
    }
    privateLinkServiceConnections: [
      {
        name: '${foundrySearch.name}-connection'
        properties: {
          privateLinkServiceId: foundrySearch.id
          groupIds: [
            'searchService'
          ]
        }
      }
    ]
  }
  dependsOn: [
    searchDnsFoundryLink
  ]
}

resource foundrySearchPrivateDnsZoneGroup 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2024-05-01' = {
  parent: foundrySearchPrivateEndpoint
  name: 'default'
  properties: {
    privateDnsZoneConfigs: [
      {
        name: 'search'
        properties: {
          privateDnsZoneId: dnsSearch.id
        }
      }
    ]
  }
}

resource foundryCosmos 'Microsoft.DocumentDB/databaseAccounts@2025-11-01-preview' = {
  name: cosmosName
  location: location
  tags: tags
  identity: {
    type: 'SystemAssigned'
  }
  kind: 'GlobalDocumentDB'
  properties: {
    databaseAccountOfferType: 'Standard'
    publicNetworkAccess: 'Disabled'
    networkAclBypass: 'None'
    ipRules: []
    isVirtualNetworkFilterEnabled: false
    minimalTlsVersion: 'Tls12'
    disableLocalAuth: true
    disableKeyBasedMetadataWriteAccess: true
    locations: [
      {
        locationName: location
        failoverPriority: 0
        isZoneRedundant: false
      }
    ]
    consistencyPolicy: {
      defaultConsistencyLevel: 'Session'
    }
    backupPolicy: {
      type: 'Continuous'
      continuousModeProperties: {
        tier: 'Continuous7Days'
      }
    }
    capacityMode: 'Serverless'
    capabilities: []
  }
}

resource foundryCosmosPrivateEndpoint 'Microsoft.Network/privateEndpoints@2024-05-01' = {
  name: '${foundryCosmos.name}-pe'
  location: location
  tags: tags
  properties: {
    subnet: {
      id: resourceId('Microsoft.Network/virtualNetworks/subnets', foundryVnet.name, foundryPrivateEndpointSubnetName)
    }
    privateLinkServiceConnections: [
      {
        name: '${foundryCosmos.name}-connection'
        properties: {
          privateLinkServiceId: foundryCosmos.id
          groupIds: [
            'Sql'
          ]
        }
      }
    ]
  }
  dependsOn: [
    cosmosDnsFoundryLink
  ]
}

resource foundryCosmosPrivateDnsZoneGroup 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2024-05-01' = {
  parent: foundryCosmosPrivateEndpoint
  name: 'default'
  properties: {
    privateDnsZoneConfigs: [
      {
        name: 'cosmos-sql'
        properties: {
          privateDnsZoneId: dnsCosmos.id
        }
      }
    ]
  }
}

resource foundryAccount 'Microsoft.CognitiveServices/accounts@2026-03-01' = {
  name: foundryName
  location: location
  tags: tags
  kind: 'AIServices'
  identity: {
    type: 'SystemAssigned'
  }
  sku: {
    name: 'S0'
  }
  properties: {
    allowProjectManagement: true
    customSubDomainName: foundryName
    disableLocalAuth: true
    dynamicThrottlingEnabled: true
    publicNetworkAccess: 'Disabled'
    restrictOutboundNetworkAccess: true
    networkAcls: {
      bypass: 'None'
      defaultAction: 'Deny'
      ipRules: []
      virtualNetworkRules: []
    }
    networkInjections: [
      {
        scenario: 'agent'
        subnetArmId: resourceId('Microsoft.Network/virtualNetworks/subnets', foundryVnet.name, foundryAgentSubnetName)
        useMicrosoftManagedNetwork: false
      }
    ]
  }
}

resource foundryProject 'Microsoft.CognitiveServices/accounts/projects@2026-03-01' = {
  parent: foundryAccount
  name: foundryProjectName
  location: location
  tags: tags
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    displayName: 'Bike Operations Enterprise Project'
    description: 'Private Foundry project for central bike manufacturing operations agents.'
  }
}

resource foundryPrivateEndpoint 'Microsoft.Network/privateEndpoints@2024-05-01' = {
  name: '${foundryAccount.name}-pe'
  location: location
  tags: tags
  properties: {
    subnet: {
      id: resourceId('Microsoft.Network/virtualNetworks/subnets', foundryVnet.name, foundryPrivateEndpointSubnetName)
    }
    privateLinkServiceConnections: [
      {
        name: '${foundryAccount.name}-connection'
        properties: {
          privateLinkServiceId: foundryAccount.id
          groupIds: [
            'account'
          ]
        }
      }
    ]
  }
  dependsOn: [
    cognitiveDnsFoundryLink
    openAiDnsFoundryLink
    aiServicesDnsFoundryLink
  ]
}

resource foundryPrivateDnsZoneGroup 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2024-05-01' = {
  parent: foundryPrivateEndpoint
  name: 'default'
  properties: {
    privateDnsZoneConfigs: [
      {
        name: 'cognitiveservices'
        properties: {
          privateDnsZoneId: dnsCognitive.id
        }
      }
      {
        name: 'openai'
        properties: {
          privateDnsZoneId: dnsOpenAi.id
        }
      }
      {
        name: 'services-ai'
        properties: {
          privateDnsZoneId: dnsAiServices.id
        }
      }
    ]
  }
}

resource modelDeployment 'Microsoft.CognitiveServices/accounts/deployments@2026-03-01' = {
  parent: foundryAccount
  name: foundryModelDeploymentName
  tags: tags
  sku: {
    name: foundryModelSkuName
    capacity: foundryModelSkuCapacity
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: foundryModelName
      version: foundryModelVersion
    }
    versionUpgradeOption: 'OnceNewDefaultVersionAvailable'
  }
}

resource storageConnection 'Microsoft.CognitiveServices/accounts/projects/connections@2026-03-01' = {
  parent: foundryProject
  name: 'byostorage'
  properties: {
    category: 'AzureStorageAccount'
    target: foundryStorage.id
    authType: 'AAD'
    useWorkspaceManagedIdentity: true
    peRequirement: 'Required'
    metadata: {
      resourceid: foundryStorage.id
      accountName: foundryStorage.name
    }
  }
}

resource searchConnection 'Microsoft.CognitiveServices/accounts/projects/connections@2026-03-01' = {
  parent: foundryProject
  name: 'byosearch'
  properties: {
    category: 'CognitiveSearch'
    target: 'https://${foundrySearch.name}.search.windows.net'
    authType: 'AAD'
    useWorkspaceManagedIdentity: true
    peRequirement: 'Required'
    metadata: {
      resourceid: foundrySearch.id
      endpoint: 'https://${foundrySearch.name}.search.windows.net'
    }
  }
}

resource cosmosConnection 'Microsoft.CognitiveServices/accounts/projects/connections@2026-03-01' = {
  parent: foundryProject
  name: 'byocosmos'
  properties: {
    category: 'CosmosDb'
    target: foundryCosmos.properties.documentEndpoint
    authType: 'AAD'
    useWorkspaceManagedIdentity: true
    peRequirement: 'Required'
    metadata: {
      resourceid: foundryCosmos.id
      endpoint: foundryCosmos.properties.documentEndpoint
    }
  }
}

resource aiServicesConnection 'Microsoft.CognitiveServices/accounts/projects/connections@2026-03-01' = {
  parent: foundryProject
  name: 'foundryai'
  properties: {
    category: 'AIServices'
    target: 'https://${foundryAccount.name}.services.ai.azure.com'
    authType: 'AAD'
    useWorkspaceManagedIdentity: true
    peRequirement: 'Required'
    metadata: {
      resourceid: foundryAccount.id
      endpoint: 'https://${foundryAccount.name}.services.ai.azure.com'
    }
  }
}

resource projectCapabilityHost 'Microsoft.CognitiveServices/accounts/projects/capabilityHosts@2026-03-01' = {
  parent: foundryProject
  name: 'agents'
  properties: {
    aiServicesConnections: [
      aiServicesConnection.name
    ]
    storageConnections: [
      storageConnection.name
    ]
    threadStorageConnections: [
      cosmosConnection.name
    ]
    vectorStoreConnections: [
      searchConnection.name
    ]
  }
  dependsOn: [
    foundryPrivateDnsZoneGroup
    foundryStoragePrivateDnsZoneGroup
    foundrySearchPrivateDnsZoneGroup
    foundryCosmosPrivateDnsZoneGroup
  ]
}

resource foundryStorageBlobRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(foundryStorage.id, foundryProject.id, 'blob-data-contributor')
  scope: foundryStorage
  properties: {
    principalId: foundryProject.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: storageBlobDataContributorRoleId
  }
}

resource foundrySearchDataRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(foundrySearch.id, foundryProject.id, 'search-index-data-contributor')
  scope: foundrySearch
  properties: {
    principalId: foundryProject.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: searchIndexDataContributorRoleId
  }
}

resource foundrySearchServiceRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(foundrySearch.id, foundryProject.id, 'search-service-contributor')
  scope: foundrySearch
  properties: {
    principalId: foundryProject.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: searchServiceContributorRoleId
  }
}

resource foundryCosmosDataRole 'Microsoft.DocumentDB/databaseAccounts/sqlRoleAssignments@2025-11-01-preview' = {
  name: guid(foundryCosmos.id, foundryProject.id, 'cosmos-data-contributor')
  parent: foundryCosmos
  properties: {
    principalId: foundryProject.identity.principalId
    roleDefinitionId: '${foundryCosmos.id}/sqlRoleDefinitions/00000000-0000-0000-0000-000000000002'
    scope: foundryCosmos.id
  }
}

module fabricCapacity './fabric-capacity.bicep' = if (deployFabricCapacity) {
  name: 'fabric-capacity-${uniqueSuffix}'
  params: {
    location: location
    fabricCapacityName: fabricCapacityName
    fabricSkuName: fabricSkuName
    fabricCapacityAdmins: fabricCapacityAdmins
    tags: tags
  }
}

output aksClusterName string = aks.name
output acrLoginServer string = acr.properties.loginServer
output sqlServerFqdn string = sqlServer.properties.fullyQualifiedDomainName
output sqlDatabaseNames array = sqlDatabaseNames
output apiManagedIdentityClientId string = apiIdentity.properties.clientId
output foundryAccountName string = foundryAccount.name
output foundryProjectName string = foundryProject.name
output foundryProjectEndpoint string = 'https://${foundryAccount.name}.services.ai.azure.com/api/projects/${foundryProject.name}'
output foundryAgentSubnetId string = resourceId('Microsoft.Network/virtualNetworks/subnets', foundryVnet.name, foundryAgentSubnetName)
output privateApiFqdn string = 'api.${dnsInternal.name}'
output privateMcpFqdn string = 'sql-mcp.${dnsInternal.name}'
output privateFabricMcpFqdn string = 'fabric-mcp.${dnsInternal.name}'
output privateApiIp string = apiPrivateIp
output privateMcpIp string = mcpPrivateIp
output privateFabricMcpIp string = fabricMcpPrivateIp
output firewallPrivateIp string = firewallPrivateIp
output fabricCapacityName string = deployFabricCapacity ? fabricCapacity!.outputs.fabricCapacityName : ''
output fabricCapacityId string = deployFabricCapacity ? fabricCapacity!.outputs.fabricCapacityId : ''
output fabricCapacitySku string = deployFabricCapacity ? fabricCapacity!.outputs.fabricCapacitySku : ''
