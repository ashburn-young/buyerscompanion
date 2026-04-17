targetScope = 'subscription'

@minLength(1)
@maxLength(64)
@description('Name of the environment (e.g., dev, staging, prod)')
param environmentName string

@minLength(1)
@description('Primary location for all resources')
param location string

@description('OpenAI model to use')
param openaiModel string = 'gpt-4o'

@description('App Service Plan SKU')
param appServiceSku string = 'B1'

@description('Client ID of a pre-created Entra ID app registration for EasyAuth. Leave empty to skip EasyAuth (API key fallback will be used).')
param easyAuthClientId string = ''

@description('Optional API key to require on mutating endpoints when EasyAuth is not configured.')
@secure()
param apiKey string = ''

// Generate unique suffix from subscription + environment
var abbrs = loadJsonContent('./abbreviations.json')
var resourceToken = toLower(uniqueString(subscription().id, environmentName, location))
var tags = { 'azd-env-name': environmentName, 'solution': 'buyer-companion-agent' }

// Resource Group
resource rg 'Microsoft.Resources/resourceGroups@2022-09-01' = {
  name: '${abbrs.resourcesResourceGroups}${environmentName}'
  location: location
  tags: tags
}

// All resources deployed into the resource group
module resources './resources.bicep' = {
  name: 'resources'
  scope: rg
  params: {
    location: location
    resourceToken: resourceToken
    tags: tags
    openaiModel: openaiModel
    appServiceSku: appServiceSku
    easyAuthClientId: easyAuthClientId
    apiKey: apiKey
  }
}

// Outputs needed by azd and post-provision scripts
output AZURE_RESOURCE_GROUP string = rg.name
output AZURE_CONTAINER_REGISTRY_NAME string = resources.outputs.acrName
output AZURE_CONTAINER_REGISTRY_ENDPOINT string = resources.outputs.acrLoginServer
output AZURE_APP_SERVICE_NAME string = resources.outputs.appServiceName
output AZURE_AI_SERVICES_ENDPOINT string = resources.outputs.aiServicesEndpoint
output AZURE_OPENAI_MODEL string = openaiModel
output APP_URL string = resources.outputs.appUrl
