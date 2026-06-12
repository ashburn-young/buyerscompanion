#!/usr/bin/env pwsh
# Post-provision hook: Build and push the container image to ACR
# This runs automatically after 'azd provision'

$ErrorActionPreference = "Stop"

# Force UTF-8 so 'az acr build' log streaming doesn't crash on Windows (cp1252 charmap)
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"

Write-Host "=== Post-Provision: Building and deploying container ===" -ForegroundColor Cyan

# Read outputs from azd
$acrName = azd env get-value AZURE_CONTAINER_REGISTRY_NAME
$rgName = azd env get-value AZURE_RESOURCE_GROUP
$appName = azd env get-value AZURE_APP_SERVICE_NAME

Write-Host "ACR: $acrName"
Write-Host "Resource Group: $rgName"
Write-Host "App Service: $appName"

# Build the frontend (Next.js static export) if not already present
Write-Host "`n--- Building frontend (Next.js static export) ---"
if (Test-Path "web") {
    Push-Location "web"
    if (-not (Test-Path "node_modules")) { npm install }
    npx next build
    if ($LASTEXITCODE -ne 0) { Pop-Location; Write-Host "ERROR: frontend build failed" -ForegroundColor Red; exit 1 }
    Pop-Location
    if (Test-Path "static") { Remove-Item -Recurse -Force "static" }
    Copy-Item -Recurse "web\out" "static"
    Write-Host "Frontend built and copied to static/" -ForegroundColor Green
}

# Build the container in ACR (no local Docker needed)
Write-Host "`n--- Building container in ACR (cloud build) ---"
$buildContext = New-Item -ItemType Directory -Path "$env:TEMP\buyercomp-build-$(Get-Date -Format 'yyyyMMddHHmmss')" -Force

# Copy only the files needed for the Docker build
$filesToCopy = @("Dockerfile", "requirements.txt", "api.py", "auth.py", "config.py",
    "ingestion.py", "orchestrator.py", "comms.py", "storage.py", "function_app.py", "host.json", "data.xlsx")
foreach ($f in $filesToCopy) {
    if (Test-Path $f) { Copy-Item $f $buildContext }
}
Copy-Item -Recurse "analysis" "$buildContext\analysis"
Copy-Item -Recurse "static" "$buildContext\static"

Write-Host "Build context: $([math]::Round(((Get-ChildItem $buildContext -Recurse | Measure-Object Length -Sum).Sum / 1MB), 1))MB"

# Use --no-logs: queues + waits for the build but skips log streaming, which crashes
# az/colorama on Windows (cp1252) under azd's captured pipe. Build runs fine server-side.
az acr build --registry $acrName --image buyercomp:latest --no-logs --file "$buildContext\Dockerfile" $buildContext
$acrExit = $LASTEXITCODE
if ($acrExit -ne 0) {
    Write-Host "ERROR: ACR build failed (exit $acrExit)" -ForegroundColor Red
    Remove-Item -Recurse -Force $buildContext
    exit 1
}

Remove-Item -Recurse -Force $buildContext
Write-Host "Container built and pushed successfully" -ForegroundColor Green

# Restart the app to pull the new image
Write-Host "`n--- Restarting App Service ---"
az webapp restart --name $appName --resource-group $rgName

# Wait for health check
Write-Host "`n--- Waiting for app to start ---"
$maxAttempts = 30
for ($i = 1; $i -le $maxAttempts; $i++) {
    try {
        $url = azd env get-value APP_URL
        $r = Invoke-RestMethod -Uri "$url/api/health" -TimeoutSec 15
        Write-Host "`nApp is HEALTHY: $($r.status)" -ForegroundColor Green
        Write-Host "URL: $url" -ForegroundColor Cyan
        break
    }
    catch {
        if ($i % 5 -eq 0) { Write-Host "  Attempt $i/$maxAttempts..." }
        if ($i -eq $maxAttempts) { Write-Host "`nApp did not respond after $maxAttempts attempts" -ForegroundColor Yellow }
    }
}

Write-Host "`n=== Deployment Complete ===" -ForegroundColor Cyan

# If EasyAuth was enabled, update the app registration redirect URI to the real app URL
$clientId = azd env get-value EASY_AUTH_CLIENT_ID 2>$null
if (-not [string]::IsNullOrWhiteSpace($clientId) -and $clientId -ne '""') {
    $appUrl = azd env get-value APP_URL
    $redirect = "$appUrl/.auth/login/aad/callback"
    Write-Host "Updating Entra app reg redirect URI -> $redirect"
    az ad app update --id $clientId --web-redirect-uris $redirect | Out-Null
    Write-Host "Redirect URI updated." -ForegroundColor Green
}
