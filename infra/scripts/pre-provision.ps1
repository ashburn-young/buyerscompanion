#!/usr/bin/env pwsh
# Pre-provision hook: auto-create Entra app registration for EasyAuth
# if the user has opted in via: azd env set ENABLE_EASYAUTH true

$ErrorActionPreference = "Stop"

$enableEasyAuth = (azd env get-value ENABLE_EASYAUTH 2>$null)
if ($enableEasyAuth -ne "true") {
    Write-Host "EasyAuth not enabled (ENABLE_EASYAUTH != 'true'). API key fallback will be used."
    # Ensure Bicep sees empty clientId (so EasyAuth block is skipped)
    azd env set EASY_AUTH_CLIENT_ID "" | Out-Null

    # Auto-generate an API key if none provided, so the app has auth of some kind
    $existingKey = azd env get-value API_KEY 2>$null
    if ([string]::IsNullOrWhiteSpace($existingKey)) {
        $newKey = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
        azd env set API_KEY $newKey | Out-Null
        Write-Host "Generated API key (saved to azd env as API_KEY). Clients must send X-Api-Key header." -ForegroundColor Yellow
    }
    exit 0
}

Write-Host "=== Pre-Provision: Setting up Entra app registration for EasyAuth ===" -ForegroundColor Cyan

$existingClientId = azd env get-value EASY_AUTH_CLIENT_ID 2>$null
if (-not [string]::IsNullOrWhiteSpace($existingClientId) -and $existingClientId -ne '""') {
    Write-Host "EASY_AUTH_CLIENT_ID already set: $existingClientId (reusing existing app reg)"
    exit 0
}

$envName = azd env get-value AZURE_ENV_NAME
$appRegName = "buyer-companion-$envName"

Write-Host "Creating Entra app registration: $appRegName"

# Check for existing app reg with the same display name (idempotent)
$existing = az ad app list --display-name $appRegName --query "[0].appId" -o tsv 2>$null
if ($existing) {
    Write-Host "Found existing app reg: $existing" -ForegroundColor Yellow
    $clientId = $existing
} else {
    # Create new app reg. Redirect URI is a placeholder; post-provision updates it.
    $clientId = az ad app create `
        --display-name $appRegName `
        --sign-in-audience AzureADMyOrg `
        --web-redirect-uris "https://placeholder.azurewebsites.net/.auth/login/aad/callback" `
        --query appId -o tsv

    if ([string]::IsNullOrWhiteSpace($clientId)) {
        Write-Host "ERROR: Failed to create app registration." -ForegroundColor Red
        Write-Host "You may need 'Application.ReadWrite.OwnedBy' permission in Entra ID." -ForegroundColor Yellow
        exit 1
    }

    # Enable ID token issuance (required for EasyAuth redirect flow)
    $objectId = az ad app show --id $clientId --query id -o tsv
    $body = '{"web":{"implicitGrantSettings":{"enableIdTokenIssuance":true}}}'
    az rest --method PATCH --uri "https://graph.microsoft.com/v1.0/applications/$objectId" --headers "Content-Type=application/json" --body $body | Out-Null

    Write-Host "Created app reg: $clientId" -ForegroundColor Green
}

azd env set EASY_AUTH_CLIENT_ID $clientId | Out-Null
Write-Host "EASY_AUTH_CLIENT_ID = $clientId (saved to azd env)"
