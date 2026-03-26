# Microsoft 365 Copilot Integration Guide

## Overview

The Buyer Companion can integrate with M365 Copilot as a **Declarative Agent** — a custom Copilot
experience that users invoke via `@BuyerCompanion` in Microsoft Teams, Outlook, or M365 Chat.

## What's Included

### 1. Declarative Agent Manifest (Ready to Deploy)

The file `m365-copilot/declarativeAgent.json` defines the agent for M365 Copilot:
- Custom instructions tuned for merchandising buyers
- Plugin references to the Buyer Companion API
- Conversation starters for common Monday review tasks

### 2. API Plugin Specification

The file `m365-copilot/openapi.yaml` exposes three API actions to Copilot:
- **Run Monday Review** — Execute the full analysis pipeline
- **Chat** — Ask follow-up questions about the analysis
- **Download Action Sheets** — Get the Excel output

### 3. Teams App Package

The `m365-copilot/manifest.json` defines the Teams app that hosts the Copilot agent.

## Deployment Steps

### Prerequisites
- Microsoft 365 Business or Enterprise license with Copilot
- Teams Admin access to sideload or publish apps
- The Buyer Companion API deployed to Azure (already done at buyercomp-api.azurewebsites.net)

### Step 1: Register in Azure AD
```bash
az ad app create --display-name "Buyer Companion Agent" \
  --sign-in-audience AzureADMyOrg \
  --web-redirect-uris "https://buyercomp-api.azurewebsites.net/.auth/login/aad/callback"
```

### Step 2: Package the Teams App
```bash
cd m365-copilot
zip -r buyer-companion-teams.zip manifest.json declarativeAgent.json openapi.yaml icon-color.png icon-outline.png
```

### Step 3: Upload to Teams Admin Center
1. Go to https://admin.teams.microsoft.com
2. Navigate to Teams apps → Manage apps → Upload new app
3. Upload `buyer-companion-teams.zip`
4. Approve the app for your organization

### Step 4: Use in M365 Copilot
Users can then:
- Type `@BuyerCompanion` in Teams chat or M365 Chat
- Ask: "Run my Monday review"
- Ask: "What are the top performers in Women's Footwear?"
- Ask: "Draft an email to my vendor about this week's performance"

## Current Integration Status

| Integration | Status | Notes |
|------------|--------|-------|
| API Backend (Azure) | Deployed | buyercomp-api.azurewebsites.net (Python 3.13, B1) |
| Web Frontend (Azure) | Deployed | Served from same app service as static files |
| AI Foundry Agents | 7 agents created | Ranker, Chase, RTV/MD, Rollup, Email Drafter, Chat, Inventory Position |
| Declarative Agent Manifest | Updated | Includes upload, inventory, configurable settings |
| API Plugin (OpenAPI v3.0) | Updated | 4 endpoints: upload, run, chat, download |
| Teams App Manifest | Created | Ready for admin upload |
| Azure AD App Registration | Requires manual step | Needs admin consent |
| Teams Admin Approval | Requires admin action | Organization policy dependent |

## Architecture

```
User → M365 Copilot → @BuyerCompanion (Declarative Agent)
                              ↓
                    API Plugin (OpenAPI spec)
                              ↓
                    Buyer Companion API (Azure App Service)
                              ↓
                    Azure AI Foundry (gpt-4o)
```
