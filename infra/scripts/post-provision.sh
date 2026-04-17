#!/bin/bash
# Post-provision hook: Build and push the container image to ACR
# This runs automatically after 'azd provision'

set -e

echo "=== Post-Provision: Building and deploying container ==="

ACR_NAME=$(azd env get-value AZURE_CONTAINER_REGISTRY_NAME)
RG_NAME=$(azd env get-value AZURE_RESOURCE_GROUP)
APP_NAME=$(azd env get-value AZURE_APP_SERVICE_NAME)

echo "ACR: $ACR_NAME"
echo "Resource Group: $RG_NAME"
echo "App Service: $APP_NAME"

# Build context with only needed files
BUILD_DIR=$(mktemp -d)
cp Dockerfile requirements.txt api.py auth.py config.py ingestion.py orchestrator.py comms.py function_app.py host.json "$BUILD_DIR/"
[ -f data.xlsx ] && cp data.xlsx "$BUILD_DIR/"
cp -r analysis "$BUILD_DIR/analysis"
cp -r static "$BUILD_DIR/static"

echo "--- Building container in ACR (cloud build) ---"
az acr build --registry "$ACR_NAME" --image buyercomp:latest --file "$BUILD_DIR/Dockerfile" "$BUILD_DIR"
rm -rf "$BUILD_DIR"

echo "--- Restarting App Service ---"
az webapp restart --name "$APP_NAME" --resource-group "$RG_NAME"

APP_URL=$(azd env get-value APP_URL)
echo ""
echo "=== Deployment Complete ==="
echo "URL: $APP_URL"

# If EasyAuth was enabled, fix the redirect URI
CLIENT_ID=$(azd env get-value EASY_AUTH_CLIENT_ID 2>/dev/null || echo "")
if [ -n "$CLIENT_ID" ] && [ "$CLIENT_ID" != '""' ]; then
    REDIRECT="$APP_URL/.auth/login/aad/callback"
    echo "Updating Entra app reg redirect URI -> $REDIRECT"
    az ad app update --id "$CLIENT_ID" --web-redirect-uris "$REDIRECT" >/dev/null
    echo "Redirect URI updated."
fi
