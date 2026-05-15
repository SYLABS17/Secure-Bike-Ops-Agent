param(
    [Parameter(Mandatory=$true)]
    [string]$AcrName,

    [string]$ImageTag = "0.1.0"
)

$ErrorActionPreference = "Stop"

$loginServer = az acr show --name $AcrName --query loginServer -o tsv
az acr login --name $AcrName
docker build -f Dockerfile.bike-ops -t "$loginServer/bike-ops-api:$ImageTag" .
docker push "$loginServer/bike-ops-api:$ImageTag"

Write-Host "Pushed $loginServer/bike-ops-api:$ImageTag"