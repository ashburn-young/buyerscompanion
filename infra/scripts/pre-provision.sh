#!/bin/bash
# Pre-provision hook: auto-create Entra app registration for EasyAuth
# if the user has opted in via: azd env set ENABLE_EASYAUTH true

set -e

ENABLE_EASYAUTH=$(azd env get-value ENABLE_EASYAUTH 2>/dev/null || echo "")

if [ "$ENABLE_EASYAUTH" != "true" ]; then
    echo "EasyAuth not enabled (ENABLE_EASYAUTH != 'true'). API key fallback will be used."
    azd env set EASY_AUTH_CLIENT_ID "" >/dev/null

    EXISTING_KEY=$(azd env get-value API_KEY 2>/dev/null || echo "")
    if [ -z "$EXISTING_KEY" ]; then
        NEW_KEY=$(openssl rand -base64 32)
        azd env set API_KEY "$NEW_KEY" >/dev/null
        echo "Generated API key (saved to azd env as API_KEY). Clients must send X-Api-Key header."
    fi
    exit 0
fi

echo "=== Pre-Provision: Setting up Entra app registration for EasyAuth ==="

EXISTING_CLIENT_ID=$(azd env get-value EASY_AUTH_CLIENT_ID 2>/dev/null || echo "")
if [ -n "$EXISTING_CLIENT_ID" ] && [ "$EXISTING_CLIENT_ID" != '""' ]; then
    echo "EASY_AUTH_CLIENT_ID already set: $EXISTING_CLIENT_ID (reusing)"
    exit 0
fi

ENV_NAME=$(azd env get-value AZURE_ENV_NAME)
APP_REG_NAME="buyer-companion-$ENV_NAME"

echo "Creating Entra app registration: $APP_REG_NAME"

EXISTING=$(az ad app list --display-name "$APP_REG_NAME" --query "[0].appId" -o tsv 2>/dev/null || echo "")
if [ -n "$EXISTING" ]; then
    echo "Found existing app reg: $EXISTING"
    CLIENT_ID="$EXISTING"
else
    CLIENT_ID=$(az ad app create \
        --display-name "$APP_REG_NAME" \
        --sign-in-audience AzureADMyOrg \
        --web-redirect-uris "https://placeholder.azurewebsites.net/.auth/login/aad/callback" \
        --query appId -o tsv)

    if [ -z "$CLIENT_ID" ]; then
        echo "ERROR: Failed to create app registration." >&2
        echo "You may need 'Application.ReadWrite.OwnedBy' permission in Entra ID." >&2
        exit 1
    fi

    OBJECT_ID=$(az ad app show --id "$CLIENT_ID" --query id -o tsv)
    az rest --method PATCH \
        --uri "https://graph.microsoft.com/v1.0/applications/$OBJECT_ID" \
        --headers "Content-Type=application/json" \
        --body '{"web":{"implicitGrantSettings":{"enableIdTokenIssuance":true}}}' >/dev/null

    echo "Created app reg: $CLIENT_ID"
fi

azd env set EASY_AUTH_CLIENT_ID "$CLIENT_ID" >/dev/null
echo "EASY_AUTH_CLIENT_ID = $CLIENT_ID (saved to azd env)"
