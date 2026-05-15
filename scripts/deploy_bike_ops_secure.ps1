param(
    [string]$Location = "eastus2",
    [string]$ResourceGroupName = "rg-bike-ops-secure",
    [string]$NamePrefix = "bikeops",
    [string]$SqlAdminLogin = "sqladminuser",
    [SecureString]$SqlAdminPassword,
    [string]$SqlAadAdminObjectId = "",
    [string]$SqlAadAdminLogin = "sql-aad-admins",
    [switch]$WhatIfOnly
)

$ErrorActionPreference = "Stop"

if (-not $SqlAdminPassword) {
    $SqlAdminPassword = Read-Host "SQL bootstrap password" -AsSecureString
}

$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($SqlAdminPassword)
try {
    $plainPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)

    $providers = @(
        "Microsoft.CognitiveServices",
        "Microsoft.Storage",
        "Microsoft.Search",
        "Microsoft.DocumentDB",
        "Microsoft.Network",
        "Microsoft.App",
        "Microsoft.ContainerService",
        "Microsoft.KeyVault",
        "Microsoft.Sql",
        "Microsoft.ContainerRegistry",
        "Microsoft.OperationalInsights",
        "Microsoft.Insights",
        "Microsoft.ManagedIdentity"
    )

    foreach ($provider in $providers) {
        Write-Host "Registering provider $provider"
        az provider register --namespace $provider | Out-Null
    }

    $templateFile = "infra/bicep/bike-ops-secure/main.bicep"
    $parameters = @(
        "resourceGroupName=$ResourceGroupName",
        "namePrefix=$NamePrefix",
        "sqlAdminLogin=$SqlAdminLogin",
        "sqlAdminPassword=$plainPassword",
        "sqlAadAdminObjectId=$SqlAadAdminObjectId",
        "sqlAadAdminLogin=$SqlAadAdminLogin"
    )

    if ($WhatIfOnly) {
        az deployment sub what-if --location $Location --template-file $templateFile --parameters $parameters
    }
    else {
        az deployment sub create --location $Location --template-file $templateFile --parameters $parameters
    }
}
finally {
    if ($bstr -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    }
}