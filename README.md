# Buyer Companion Agent

An end-to-end AI-powered merchandising assistant that automates the Monday morning review process for retail buyers. Built on Azure AI Foundry (gpt-4o) with Entra ID authentication, deployed as an Azure App Service, and designed for integration with Microsoft 365 Copilot.

**Live URL:** https://buyercomp-api.azurewebsites.net  
**Current version:** v3.2 (production-hardened)  
**Status:** ✅ Production-ready for demo, pilot, single-tenant production, and controlled multi-customer rollouts. See [Production-Readiness Assessment](#production-readiness-assessment).

---

## Table of Contents

- [Problem Statement](#problem-statement)
- [Solution Overview](#solution-overview)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Analysis Engine (5 Tools)](#analysis-engine-5-tools)
- [Web Dashboard (Next.js)](#web-dashboard-nextjs)
- [API Backend (FastAPI)](#api-backend-fastapi)
- [AI Foundry Agents](#ai-foundry-agents)
- [M365 Copilot Integration](#m365-copilot-integration)
- [Data Schema](#data-schema)
- [Configuration & Settings](#configuration--settings)
- [Deployment](#deployment)
- [Production-Readiness Assessment](#production-readiness-assessment)
- [Customer Finalization Checklist](#customer-finalization-checklist)
- [Local Development](#local-development)
- [Running Tests](#running-tests)
- [License](#license)

---

## Problem Statement

Assistant Buyers manage 5-10 vendors and spend multiple hours every Monday on repetitive work:
- Running sales worksheets in Excel
- Identifying top/bottom SKUs per subcategory
- Deciding chase orders (replenishment) vs. exit actions (RTV/markdown)
- Emailing reports to managers, planners, and vendors
- Taking vendor calls ("Where are my sales?")

This is a **revenue-driving, P&L-owning function** — not a cost center. The Buyer Companion automates
the data analysis and communication drafting, freeing buyers to focus on strategic decisions.

## Solution Overview

The Buyer Companion runs a 7-step pipeline that transforms raw vendor Excel data into:

1. **Top/Bottom 5 Rankings** — per subcategory by Units Sold
2. **Chase Order Recommendations** — 4-week quantities with A/B/C priority
3. **RTV/Markdown Actions** — WOS-based exit strategy with $ impact
4. **Inventory Position** — item-level OH/IT in units and dollars with WOS
5. **Subcategory Rollups** — decision-ready summary for the buyer stand-up
6. **Action Sheet Excel Workbooks** — formatted, one tab per subcategory
7. **AI-Drafted Emails** — plain-text emails for manager, planner, and vendor

All powered by **gpt-4o on Azure AI Foundry** with **Entra ID authentication** (no API keys).

---

## Architecture

### Reference Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           BUYER COMPANION AGENT                                 │
│                     Azure App Service (B1 Linux Container)                      │
│  ┌───────────────────────────────────────────────────────────────────────────┐  │
│  │                                                                           │  │
│  │  ┌─────────────┐     ┌──────────────────────────────────────────────┐    │  │
│  │  │   Next.js    │     │           FastAPI Backend (Python 3.13)      │    │  │
│  │  │  Frontend    │     │                                              │    │  │
│  │  │  (Static)    │     │  /api/upload   → Workbook Ingestion          │    │  │
│  │  │             │     │  /api/run      → 7-Step Analysis Pipeline    │    │  │
│  │  │  Tailwind   │     │  /api/results  → Cached Results              │    │  │
│  │  │  Recharts   │     │  /api/chat     → AI Chat (gpt-4o)           │    │  │
│  │  │  7 Tabs     │     │  /api/download → Action Sheet Excel          │    │  │
│  │  │             │     │  /api/health   → Health Check                │    │  │
│  │  └──────┬──────┘     └───────────┬──────────────────────────────────┘    │  │
│  │         │ HTTP                   │                                       │  │
│  │         └─────────┬──────────────┘                                       │  │
│  │                   │                                                       │  │
│  │    ┌──────────────▼──────────────────────────────────────────┐            │  │
│  │    │              Analysis Engine (Pandas + openpyxl)         │            │  │
│  │    │                                                          │            │  │
│  │    │  1. ranker.py       → Top/Bottom N per subcategory       │            │  │
│  │    │  2. chase.py        → Chase orders + A/B/C priority      │            │  │
│  │    │  3. rtv_markdown.py → RTV/Markdown with $ impact         │            │  │
│  │    │  4. rollup.py       → Subcategory decision summary       │            │  │
│  │    │  5. action_sheets.py → Formatted Excel workbooks         │            │  │
│  │    │                                                          │            │  │
│  │    └──────────────────────────────────────────────────────────┘            │  │
│  │                                                                           │  │
│  └───────────────────────────────────────────────────────────────────────────┘  │
│                                                                                 │
└─────────┬───────────────────────────┬───────────────────────────────┬───────────┘
          │                           │                               │
          ▼                           ▼                               ▼
┌─────────────────┐   ┌───────────────────────────┐   ┌───────────────────────┐
│ Azure Container │   │    Azure AI Foundry        │   │    Microsoft Entra ID │
│ Registry (ACR)  │   │                            │   │                       │
│                 │   │  Model: gpt-4o             │   │  DefaultAzureCredential│
│ buyercompacr    │   │  Project: generaluse-5255  │   │  System Managed       │
│ .azurecr.io     │   │                            │   │  Identity (no keys)   │
│                 │   │  ┌──────────────────────┐  │   │                       │
│ Image:          │   │  │  7 AI Foundry Agents  │  │   └───────────────────────┘
│ buyercomp:latest│   │  │  ─────────────────── │  │
└─────────────────┘   │  │  1. SKU Ranker        │  │   ┌───────────────────────┐
                      │  │  2. Chase Advisor      │  │   │  M365 Copilot Agent   │
                      │  │  3. RTV/MD Advisor     │  │   │  (Declarative Agent)  │
                      │  │  4. Rollup Builder     │  │   │                       │
                      │  │  5. Email Drafter      │  │   │  @BuyerCompanion      │
                      │  │  6. Chat Assistant     │  │   │  in Teams / Outlook   │
                      │  │  7. Inventory Analyst  │  │   │                       │
                      │  └──────────────────────┘  │   └───────────────────────┘
                      └────────────────────────────┘
```

### Data Flow

```
Vendor Excel     Upload      Ingestion &     Analysis        AI Drafting     Human Review
  (.xlsx)    ───────────>   Normalization  ───────────>     & Chat Q&A    ───────────>
                                │                               │                │
                        ┌───────▼───────┐              ┌───────▼───────┐   ┌────▼─────┐
                        │ Validate cols │              │  gpt-4o       │   │ Approve  │
                        │ Normalize %   │              │  Email draft  │   │ Edit     │
                        │ Compute WOS   │              │  Chat answers │   │ Reject   │
                        │ Calc GM%      │              │  Plain text   │   │ Send     │
                        └───────────────┘              └───────────────┘   └──────────┘
```

### Technology Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **AI Model** | Azure AI Foundry (gpt-4o) | Email drafting, chat Q&A, analysis reasoning |
| **Auth** | Microsoft Entra ID (DefaultAzureCredential) | Zero API keys — system managed identity |
| **API Backend** | FastAPI + Gunicorn + Uvicorn (Python 3.13) | REST endpoints, pipeline orchestration |
| **Frontend** | Next.js 15 + Tailwind CSS + Recharts | Static export served from FastAPI |
| **Analysis** | Pandas + openpyxl | Deterministic calculations (no LLM for math) |
| **Container** | Docker + Azure Container Registry | Reproducible builds, fast deploys |
| **Hosting** | Azure App Service (Linux B1 Container) | Single container serves API + frontend |
| **AI Agents** | Azure AI Foundry Assistants API | 7 specialized agents for each pipeline step |
| **M365 Integration** | Declarative Copilot Agent + OpenAPI Plugin | `@BuyerCompanion` in Teams/Outlook |

---

## Project Structure

```
buyer-companion-agent/
│
├── analysis/                          # 5 deterministic analysis tools
│   ├── __init__.py
│   ├── ranker.py                      # Tool 1: Top/Bottom N SKU ranker
│   ├── chase.py                       # Tool 2: Chase quantity calculator
│   ├── rtv_markdown.py                # Tool 3: RTV/markdown recommender
│   ├── rollup.py                      # Tool 4: Subcategory rollup summary
│   └── action_sheets.py              # Tool 5: Excel action sheet generator
│
├── web/                               # Next.js frontend (static export)
│   ├── src/
│   │   ├── app/
│   │   │   ├── layout.tsx             # Root layout with Inter font
│   │   │   ├── page.tsx               # Main dashboard (all tabs/views)
│   │   │   └── globals.css            # Light theme with indigo/teal accents
│   │   ├── components/
│   │   │   └── ui/index.tsx           # Card, MetricCard, Badge, Button, Tabs,
│   │   │                              # DataTable, Progress, Select components
│   │   └── lib/
│   │       └── utils.ts               # cn(), fmt(), fmtCurrency(), api() helper
│   ├── next.config.mjs                # Static export config
│   ├── package.json                   # Next.js 15, Recharts, Lucide, Framer Motion
│   └── tsconfig.json
│
├── m365-copilot/                      # Microsoft 365 Copilot integration assets
│   ├── declarativeAgent.json          # Copilot declarative agent manifest
│   ├── openapi.yaml                   # OpenAPI 3.0 plugin spec (4 endpoints)
│   ├── manifest.json                  # Teams app packaging manifest
│   └── README.md                      # Integration guide and deployment steps
│
├── static/                            # Built frontend (auto-generated, deployed)
│
├── api.py                             # FastAPI backend (API + static file serving)
├── auth.py                            # Entra ID token provider (httpx auth handler)
├── cli.py                             # Local CLI runner
├── comms.py                           # Email drafter (gpt-4o + template fallback)
├── config.py                          # AnalysisConfig + AppConfig dataclasses
├── ingestion.py                       # Excel workbook reader + validator
├── orchestrator.py                    # 7-step pipeline orchestrator
├── function_app.py                    # Azure Functions triggers (timer + HTTP)
│
├── data.xlsx                          # Bundled synthetic Hercules vendor data
├── requirements.txt                   # Python dependencies
├── host.json                          # Azure Functions host config
├── local.settings.json                # Local dev environment variables
├── .deployignore                      # Files excluded from Azure deployment
│
└── tests/
    └── test_analysis.py               # 8 unit tests for all analysis tools
```

---

## Analysis Engine (5 Tools)

All analysis is **deterministic** — no LLM is used for calculations. This ensures consistent,
auditable results. The LLM (gpt-4o) is only used for email drafting and chat Q&A.

### Tool 1: Top/Bottom Ranker (`analysis/ranker.py`)

Groups all SKUs by Subcategory, sorts by Units Sold (tie-break: Total $ Sold),
and returns the Top N and Bottom N per subcategory.

- **Configurable:** Top N and Bottom N (default: 5 each)
- **Edge case:** If a subcategory has fewer than 2N SKUs, splits at the median
- **Output columns:** SKU, Item Name, Color, Units Sold, Total $ Sold, GM%, Net Margin%, WOS, Units OH, Units In Transit

### Tool 2: Chase Calculator (`analysis/chase.py`)

For each Top-ranked SKU, calculates a 4-week chase (replenishment) quantity:

```
chase_qty = max(0, (LW_Units_Sold x chase_weeks) - (Units_OH + Units_In_Transit))
```

Priority assignment (per subcategory):
- **A** = Top-third GM$ contribution AND WOS < 16 (high value, low inventory)
- **B** = Mid-third GM$ OR WOS 16-20 (moderate)
- **C** = Remainder (monitor)

PO Date = closest Friday from today.

- **Configurable:** Chase horizon (default: 4 weeks)
- **Note:** If all chase quantities are zero, it means current inventory covers projected demand

### Tool 3: RTV/Markdown Recommender (`analysis/rtv_markdown.py`)

For each Bottom-ranked SKU, applies a decision rule:

- **WOS >= threshold** → Return to Vendor (RTV)
  - $ recovered = Units_OH x Cost
  - Time to clear: "Immediate (vendor approval required)"
- **WOS < threshold** → Markdown
  - 20% if GM% > 50%, 25% if GM% > 40%, 30% otherwise
  - $ margin loss = Units_OH x Retail_Price x markdown_pct
  - Weeks to clear = Units_OH / (LW_Units_Sold x 1.4)

- **Configurable:** WOS threshold (default: 20)

### Tool 4: Subcategory Rollup (`analysis/rollup.py`)

Aggregates chase and exit actions into a one-row-per-subcategory summary:

| Field | Description |
|-------|-------------|
| Chase SKUs | Count with positive chase quantity |
| Total Chase Units | Sum of chase quantities |
| Est. GM$ Uplift | Sum of GM$ contribution for chased SKUs |
| RTV SKUs | Count flagged for return |
| RTV Units OH | Sum of on-hand units for RTV items |
| RTV $ Recovered | Estimated dollar recovery |
| Markdown SKUs | Count flagged for markdown |
| Est. MD $ Loss | Estimated margin erosion |
| Avg Weeks to Clear | Average time to sell through markdown inventory |

### Tool 5: Action Sheet Generator (`analysis/action_sheets.py`)

Produces a formatted Excel workbook with styled headers:
- **Summary** tab with the full rollup table
- **One tab per subcategory**, each containing:
  - (A) Top-5 Chase Orders table
  - (B) Bottom-5 RTV recommendations table
  - (C) Bottom-5 Markdown recommendations table
- Auto-sized columns, header styling (white text on navy background)

---

## Web Dashboard (Next.js)

The frontend is built with **Next.js 15** (static export) + **Tailwind CSS** + **Recharts**.
Design uses a light theme with **white background**, **indigo (#4F46E5)** and **teal (#0D9488)**
as complementary accent colors.

### Dashboard Tabs

| Tab | Features |
|-----|----------|
| **Overview** | Units/Revenue toggle bar chart, Revenue Distribution pie chart, Top/Bottom 5 table with subcategory filter |
| **Chase Orders** | Priority pie chart + WOS vs GM$ scatter (hidden when zero chase). Chase order table with A/B/C badges |
| **Exit Actions** | Side-by-side RTV (amber) and Markdown (red) bar charts. Action detail table with $ impact |
| **Inventory Position** | 4 KPI cards (OH/IT units + dollars), stacked bar chart with $/Units toggle, item-level inventory table |
| **Rollup** | Grouped bar chart with $ impact on hover tooltip. Summary table + Excel download button |
| **Emails** | Human-in-the-loop review: Edit, Approve & Send, or Reject each email draft |
| **Chat** | Conversational AI (gpt-4o) grounded in the full pipeline data. Suggested questions + chat history |

### Interactive KPI Cards

The 4 summary cards at the top (Total SKUs, Chase Opportunities, RTV Recommended, Markdown Actions)
include:
- **Hover tooltip** explaining what the metric means
- **Click to chat** — clicking takes you to the Chat tab with a pre-filled question about that metric

### Settings Panel

Accessible via the gear icon in the header:
- Top N / Bottom N sliders (1-20)
- WOS → RTV Threshold (15-30)
- Chase Horizon in weeks (2-8)
- Upload custom .xlsx workbook
- New Session / Reset button

---

## API Backend (FastAPI)

The API (`api.py`) serves both the REST endpoints and the static frontend from a single process.

### Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Health check |
| `/api/upload` | POST | Upload .xlsx workbook (multipart/form-data) |
| `/api/run` | POST | Run the full 7-step pipeline |
| `/api/results` | GET | Get the latest pipeline results |
| `/api/chat` | POST | AI-powered Q&A about the analysis |
| `/api/download-actions` | GET | Download the action sheets Excel file |
| `/` | GET | Serve the web dashboard |

### Chat Intelligence

The `/api/chat` endpoint provides two tiers of intelligence:

1. **AI-powered (gpt-4o):** When Azure AI Foundry is configured, the chat endpoint passes
   rich data context (subcategory sales, top/bottom SKUs, chase orders, RTV/markdown actions,
   rollup, category revenue, inventory position) to gpt-4o for natural language answers.
   All responses are server-side stripped of markdown formatting.

2. **Data-driven fallback:** When AI is unavailable (network issues, token expiry), the
   fallback handler answers common questions directly from stored pipeline data:
   - Category revenue rankings with percentages
   - Top/bottom performing SKUs with details
   - RTV and markdown recommendations
   - Chase opportunity explanations
   - Vendor information

### Authentication (Entra ID)

The `auth.py` module implements a custom `httpx.Auth` handler that:
- Uses `DefaultAzureCredential` for automatic credential discovery
- Acquires tokens scoped to `https://ai.azure.com/.default`
- Injects a **fresh token per request** (not cached in headers)
- Works with Azure CLI locally and managed identity in production

---

## AI Foundry Agents

7 specialized agents are deployed in the Azure AI Foundry project (`generaluse-5255`).
Each agent has tailored instructions for its specific analysis step.

| Agent | ID | Purpose |
|-------|-----|---------|
| **Ranker** | `asst_xeaqosJXY1tuqbRVbFgegIww` | Ranks Top/Bottom N SKUs per subcategory with all KPI columns |
| **Chase Calculator** | `asst_OFRZjjk6gjQXcfEg2ThxeZsu` | Calculates chase quantities with configurable horizon and A/B/C priority |
| **RTV/Markdown** | `asst_i01gn7gW08jHB8Zys0k8ZYOt` | Recommends RTV (WOS >= threshold) or markdown with $ impact analysis |
| **Rollup** | `asst_zOjtYvw4xzcpaowKgjhPoHaL` | Aggregates per-subcategory with inventory position |
| **Email Drafter** | `asst_G3oUQRTgVaaHI8mcCljgBcWh` | Drafts plain-text emails for manager, planner, and vendor |
| **Chat Assistant** | `asst_7YzcpD6PbpZZefWar63WeWrF` | Answers questions with access to full pipeline data |
| **Inventory Position** | `asst_W15wYKXYRW6ZtjG5eXfzLr2b` | Item-level and subcategory inventory in units/dollars/WOS |

### Agent Design Principles

- **No markdown:** All agents are instructed to never use `**`, `*`, `##`, or `__`
- **Deterministic math:** Agents describe formulas but actual calculations use Python code
- **Configurable:** Agents reference configurable thresholds (N, WOS, chase weeks)
- **Plain text output:** Designed for pasting into Outlook/Teams without rendering issues

---

## M365 Copilot Integration

The solution includes ready-to-deploy assets for Microsoft 365 Copilot:

### Files

| File | Purpose |
|------|---------|
| `m365-copilot/declarativeAgent.json` | Defines the `@BuyerCompanion` Copilot agent with 6 conversation starters |
| `m365-copilot/openapi.yaml` | OpenAPI 3.0 plugin exposing 4 API actions (upload, run, chat, download) |
| `m365-copilot/manifest.json` | Teams app packaging manifest with icons and permissions |
| `m365-copilot/README.md` | Step-by-step integration guide |

### How It Works

```
User in Teams/M365 Chat
        │
        ▼
@BuyerCompanion "Run my Monday review"
        │
        ▼
Copilot Declarative Agent
        │ (reads openapi.yaml)
        ▼
API Plugin → POST /api/run
        │
        ▼
Buyer Companion API (Azure App Service)
        │
        ▼
Azure AI Foundry (gpt-4o) + Analysis Engine
        │
        ▼
Results returned to Copilot → Displayed in Teams
```

### Deployment Steps

1. Register an Azure AD app for the Buyer Companion
2. Package the Teams app (zip the m365-copilot/ directory with icons)
3. Upload to Teams Admin Center
4. Users invoke via `@BuyerCompanion` in Teams or M365 Chat

See `m365-copilot/README.md` for full instructions.

---

## Data Schema

The solution expects an Excel workbook with a sheet named "Hercules Vendor Data" containing
1,000+ rows of SKU-level data with these 20 columns:

| Column | Type | Example |
|--------|------|---------|
| SKU | String | HRC-W-10001 |
| Item Name | String | Hercules Women's White Training Shoes - L |
| Category | String | Footwear / Apparel / Accessories / Gear / Outerwear |
| Subcategory | String | Women's Footwear / Men's Tops / Children's Accessories |
| Color | String | White / Navy / Red / Blue |
| Cost | Currency | $36.00 |
| Retail Price | Currency | $75.60 |
| Avg Sales Price | Currency | $65.77 |
| LW Units Sold | Integer | 5 (last week) |
| Units Sold | Integer | 84 (cumulative) |
| LW $ Sold | Currency | $328.86 |
| Total $ Sold | Currency | $5,524.85 |
| Units OH | Integer | 39 (on-hand) |
| Units In Transit | Integer | 67 |
| Total Units | Integer | 106 (OH + In Transit) |
| WOS | Decimal | 21.2 (weeks of supply) |
| Gross Margin % | Decimal | 0.524 (52.4%) |
| Net Margin % | Decimal | 0.453 (45.3%) |
| Sell-Through Rate % | Decimal | 0.60 (60%) |
| Return Rate % | Decimal | 0.042 (4.2%) |

The ingestion module (`ingestion.py`) validates the schema, coerces types, normalizes
percentages (0-100 vs 0-1), and flags rows with missing critical values.

---

## Configuration & Settings

### Analysis Thresholds (`config.py`)

| Setting | Default | Description |
|---------|---------|-------------|
| `top_n` | 5 | Number of top SKUs per subcategory |
| `bottom_n` | 5 | Number of bottom SKUs per subcategory |
| `chase_weeks` | 4 | Chase quantity horizon |
| `wos_rtv_threshold` | 20.0 | WOS cutoff: >= this = RTV, < this = markdown |
| `wos_priority_a` | 16.0 | WOS ceiling for A-priority chase |
| `wos_priority_b_upper` | 20.0 | WOS ceiling for B-priority chase |
| `md_pct_high_gm` | 0.20 | 20% markdown for GM% > 50% |
| `md_pct_mid_gm` | 0.25 | 25% markdown for GM% 40-50% |
| `md_pct_low_gm` | 0.30 | 30% markdown for GM% < 40% |
| `md_lift_factor` | 0.40 | Expected unit sales lift from markdown |

### Environment Variables

| Variable | Description |
|----------|-------------|
| `FOUNDRY_BASE_URL` | Azure AI Foundry project endpoint |
| `OPENAI_MODEL` | Model name (default: gpt-4o) |
| `GRAPH_CLIENT_ID` | Microsoft Graph client ID (for email sending) |
| `GRAPH_TENANT_ID` | Azure AD tenant ID |

All configurable from the web UI's settings panel (gear icon).

---

## Deployment

### Quick Deploy (Customer / New Subscription)

The fastest way to deploy into **your own** Azure subscription:

```bash
# 1. Install Azure Developer CLI (once)
#    https://aka.ms/install-azd

# 2. Authenticate
azd auth login

# 3. Deploy (one command — creates all Azure resources, builds container, deploys)
azd up
```

You will be prompted for an **environment name** (e.g. `dev`) and a **location** (e.g. `eastus`). The deployment:

- Generates a random `API_KEY` and stores it in Key Vault
- Creates Resource Group, App Service (Linux B1), ACR, Storage, Redis, Key Vault, App Insights, Log Analytics
- Builds & pushes the container image via ACR cloud build (no local Docker required)
- Grants the app managed identity the required RBAC roles (Cognitive Services User, AcrPull, Storage Blob Data Contributor, Key Vault Secrets User)
- Prints the app URL and `API_KEY` for you to use

**To use the API** after deploy:

```bash
# Get the generated API key
API_KEY=$(azd env get-value API_KEY)
APP_URL=$(azd env get-value APP_URL)

curl -H "X-Api-Key: $API_KEY" $APP_URL/api/health
```

### Optional: Enable Entra ID SSO (EasyAuth)

By default, the API is protected by a generated API key. To require Entra ID sign-in instead:

```bash
azd env set ENABLE_EASYAUTH true
azd up
```

The `pre-provision` hook will auto-create an Entra app registration (requires the deploying user to have the default `Application.ReadWrite.OwnedBy` Entra permission — available to all users by default unless your tenant admin has restricted it). Post-provision updates the redirect URI automatically.

### Redeploying code changes

```bash
azd deploy           # just rebuild + push container
azd up               # reprovision infra + deploy
```

### Deploying via GitHub Actions

The repo includes `.github/workflows/deploy.yml` that runs a **three-stage pipeline** on push to `main`:

1. **`test`** — runs `pytest` (38 backend tests) and `tsc --noEmit` against the frontend. Blocks the rest of the pipeline on failure.
2. **`deploy-staging`** — provisions/deploys to the `staging` GitHub Environment, then runs a health check.
3. **`deploy-prod`** — provisions/deploys to the `production` GitHub Environment. Requires manual approval (configured per the `production` environment's protection rules in repo settings).

Configure these repo variables and secrets:

| Name | Type | Scope | Example | Notes |
|------|------|-------|---------|-------|
| `AZURE_CLIENT_ID` | var | repo | `<app reg client id>` | Federated identity for OIDC login |
| `AZURE_TENANT_ID` | var | repo | `<tenant id>` | |
| `AZURE_SUBSCRIPTION_ID` | var | repo | `<sub id>` | Used by prod (and staging if `_STAGING` not set) |
| `AZURE_SUBSCRIPTION_ID_STAGING` | var | repo (optional) | `<sub id>` | Use a separate sub for staging if desired |
| `AZURE_LOCATION` | var | repo | `eastus` | |
| `AZURE_ENV_NAME` | var | repo | `prod` | azd env for production deploy |
| `EASY_AUTH_CLIENT_ID` | var | repo (optional) | `<entra app id>` | Skip to use API-key auth instead |
| `EASY_AUTH_CLIENT_ID_STAGING` | var | repo (optional) | `<staging entra app id>` | |
| `API_KEY` | secret | `production` env | `<random>` | Auto-generated by pre-provision hook if omitted |
| `API_KEY_STAGING` | secret | `staging` env (optional) | `<random>` | |

**Required GitHub Environments:** Create `staging` and `production` in repo Settings → Environments. Add **required reviewers** to `production` to enforce the manual approval gate.

Dependabot is also enabled (`.github/dependabot.yml`) for pip, npm, GitHub Actions, and Docker base images.

---

### Existing Demo Environment (reference)

The original demo was deployed to these resources in Sweden Central — this documents what the live endpoint looks like:

### Azure Resources

| Resource | Type | Details |
|----------|------|---------|
| `rg-buyercomp` | Resource Group | Sweden Central |
| `plan-buyercomp` | App Service Plan | Linux B1 |
| `buyercomp-api` | App Service | Container mode, serves API + static frontend |
| `buyercompacr` | Container Registry | Basic SKU, admin enabled |
| Managed Identity | System-assigned | Cognitive Services User role for AI Foundry |

### Deploy Commands (Container)

```bash
# 1. Build the frontend
cd web && npx next build
cd ..
rm -rf static && cp -r web/out static

# 2. Build and push Docker image
docker build -t buyercompacr.azurecr.io/buyercomp:latest .
az acr login --name buyercompacr
docker push buyercompacr.azurecr.io/buyercomp:latest

# 3. Restart to pull new image
az webapp restart --name buyercomp-api --resource-group rg-buyercomp
```

### App Service Settings

| Setting | Value |
|---------|-------|
| `WEBSITES_PORT` | `8000` |
| `WEBSITES_ENABLE_APP_SERVICE_STORAGE` | `false` |
| `FOUNDRY_BASE_URL` | AI Foundry endpoint URL |
| `OPENAI_MODEL` | `gpt-4o` |
| Startup Command | `gunicorn api:app --bind 0.0.0.0:8000 --timeout 600 --workers 2 --worker-class uvicorn.workers.UvicornWorker` |

---

## Production-Readiness Assessment

This solution has been through a senior-developer-level review and v3.2 closes nine of thirteen identified production-readiness gaps. The remaining four items are deliberately deferred because they require product/SLA decisions, not engineering work.

### What's in place (v3.2)

| Area | Status | Implementation |
|------|--------|----------------|
| **Security** | ✅ A | No plaintext secrets in IaC, managed identity for AI Services / Storage / ACR / Key Vault, Key Vault-backed secret references, input validation, magic-byte file-type checks, path-traversal blocks, filename sanitization, rate limiting via slowapi, optional API key auth, EasyAuth-ready, TLS 1.2 enforced, FTPS disabled, HTTP/2 enabled, non-root container (uid 1001), Storage `allowSharedKeyAccess: false`, AI Services `disableLocalAuth: true` |
| **Multi-tenancy** | ✅ B+ | Per-tenant session scoping via `X-Tenant-Id` header, EasyAuth principal ID, or hashed API key. Sanitized to alnum/`-`/`_` (≤64 chars). All `_store_set/get` calls keyed by tenant. |
| **Observability** | ✅ A | Structured JSON logs (`LOG_FORMAT=json`), `X-Request-Id` middleware, App Insights wired, **availability test** running every 5 min from 3 regions, **5xx metric alert** with action group, App Insights 50% sampling, Log Analytics daily cap 1 GB |
| **Reliability** | ✅ B+ | `/api/health` (liveness) + `/api/ready` (active dep checks) endpoints, App Service `healthCheckPath`, `alwaysOn: true`, Redis-optional with graceful in-memory fallback, JSON-serialized session payloads (no pickle RCE risk) |
| **Resource hygiene** | ✅ A | Bounded LRU in-memory store (`MAX_IN_MEMORY_SESSIONS`, default 100), Redis TTL (`SESSION_TTL_SECONDS`, default 3600), **blob lifecycle policy** (uploads expire 30 d, action sheets 90 d), Storage soft-delete 7 d |
| **API surface** | ✅ A− | Versioned `/api/v1/*` aliases for forward-compat, schema-validated bodies (`pydantic` with bounds), `X-Request-Id` echoed in responses, CORS rejects `*` + credentials at startup |
| **CI/CD** | ✅ A | Three-stage GitHub Actions pipeline: `test` → `deploy-staging` → `deploy-prod` (manual approval). `pytest` + `tsc` on every push. Dependabot watching pip/npm/actions/docker. OIDC federated credentials (no long-lived service principal secrets) |
| **Testing** | ✅ B+ | 38 backend tests (analysis, API integration, storage, config) all passing. Vitest + jsdom scaffolded for frontend with utility tests. |
| **Customer deploy UX** | ✅ A | Single-command `azd up` (creates RG, App Service, ACR, Storage, Redis, Key Vault, App Insights, Log Analytics, deploys gpt-4o, assigns 4 RBAC roles, generates API key, builds & pushes container via ACR cloud build, restarts and polls health). Optional `ENABLE_EASYAUTH=true` auto-creates Entra app reg via `azd` pre-provision hook. |

### What's deferred — and why

These four items are honest gaps, but each requires you to make a product decision before it's safe to implement. Closing them prematurely would bake in the wrong assumption.

| Item | Decision needed before implementing |
|------|-------------------------------------|
| **Async pipeline** (Celery / Azure Queue / Durable Functions) | Is single-user-per-tenant peak < 60 s acceptable, or do you need concurrent throughput for many users in the same tenant? Today the pipeline runs synchronously on the request worker — fine for ≤2 concurrent users on a B1 plan. |
| **Multi-region DR** (geo-replicated Storage, Front Door, paired App Service) | What's the SLO target — 99.5% (single region is fine), 99.9%, or 99.95% (need geo-failover)? DR doubles infra cost. |
| **Load-test artifacts** (k6 scripts, baseline RPS report) | What's the customer's expected concurrent user count and target RPS? Without this number, generated load tests are theatre. |
| **Playwright E2E** (browser-based smoke tests in CI) | Are you willing to add ~5 min to every PR build for cross-browser coverage? Vitest unit tests are already in place. |

### Verdict by use case

| Use case | Status |
|----------|--------|
| Internal demo (single vendor) | ✅ **Ship it** |
| Single-customer pilot | ✅ **Ship it** — confident production deploy |
| 5–50 customers across separate Azure subscriptions | ✅ **Ship it** — per-tenant scoping closed the multi-tenant blocker |
| Public SaaS, 1000+ tenants in shared infra | ⚠️ **Close the deferred 4 first**, especially async pipeline + load testing |

### How to keep the assessment current

The CI test job will catch most regressions before they reach prod. Re-run the full assessment whenever you:
- Add new endpoints (do they need rate limiting and tenant scoping?)
- Add new dependencies (does Dependabot have coverage?)
- Change the data model (does the lifecycle policy still apply?)
- Cross 50 tenants or 100 RPS (it's time to revisit the deferred four)

---

## Customer Finalization Checklist

This is the **complete list** of what a customer must do to take v3.2 from `git clone` to running in their own production environment. The whole thing is realistically a half-day of work for one engineer.

### 1. Prerequisites (one-time, ~15 min)

| Check | How |
|-------|-----|
| Azure subscription with **Contributor** at the resource group scope (or Owner at sub level for first deploy so RBAC role assignments work) | Confirm in Azure Portal → Subscriptions → IAM |
| Azure CLI installed | `winget install -e --id Microsoft.AzureCLI` (Windows) or `brew install azure-cli` (Mac) |
| Azure Developer CLI (`azd`) installed | `winget install -e --id Microsoft.Azd` or `brew tap azure/azd && brew install azd` |
| Node.js 20+ and Python 3.13+ installed | Required only if you want to build/test locally; `azd up` does cloud builds |
| `gpt-4o` quota in your target region | `az cognitiveservices usage list --location eastus -o table` (need ≥30 capacity units). If your region lacks quota, either request more or set `openaiModel: 'gpt-4o-mini'` in `infra/main.parameters.json`. |
| Entra permission `Application.ReadWrite.OwnedBy` (only if you'll enable SSO) | Default for all users unless your tenant admin restricted it. If restricted, your admin will need to create the app registration manually — see step 4. |

### 2. Initial deploy (~8 minutes)

```bash
git clone https://github.com/<your-fork>/buyerscompanion
cd buyerscompanion
azd auth login
azd up
```

You'll be prompted for:
- **Environment name** (e.g. `prod`)
- **Azure location** (e.g. `eastus`)
- **Subscription** (if you have more than one)

`azd up` will then unattended:
1. Create RG + App Service Plan (B1 Linux) + App Service + ACR + Storage + Redis + Key Vault + App Insights + Log Analytics
2. Deploy `gpt-4o` to a new Azure AI Services account
3. Grant the app's managed identity 4 RBAC roles
4. Generate a random API key, store it in Key Vault
5. Build the container via ACR cloud build (no local Docker required)
6. Push the image, restart the App Service, poll `/api/health` until 200
7. Print the app URL and the API key

### 3. Post-deploy smoke tests (~5 minutes)

Run all of these against the URL printed by `azd up`:

```bash
APP_URL=$(azd env get-value APP_URL)
API_KEY=$(azd env get-value API_KEY)

# Liveness
curl -fsS $APP_URL/api/health | jq

# Readiness (verifies Redis, Storage, AI dependencies)
curl -fsS $APP_URL/api/ready | jq

# Versioned alias should return same payload
curl -fsS $APP_URL/api/v1/health | jq

# Tenant-scoped header is accepted
curl -fsS -H "X-Tenant-Id: smoke-test" $APP_URL/api/health -i | grep -i "x-request-id"

# Auth-protected endpoint requires the key
curl -fsS -H "X-Api-Key: $API_KEY" -X POST $APP_URL/api/run \
     -H "Content-Type: application/json" -d '{}'
```

Expected: `version: "3.2"` everywhere, `X-Request-Id` header on every response, `/api/ready` returns `status: ok` with `ai: configured`.

### 4. Choose your authentication model (~10 minutes)

Pick **one** — you can switch later.

**Option A: API key (default).** Already done by `azd up`. Distribute the key to API consumers; rotate by re-deploying with `azd env set API_KEY <new-value>` then `azd deploy`.

**Option B: Entra ID SSO (recommended for browser-based use).**
```bash
azd env set ENABLE_EASYAUTH true
azd up
```
Pre-provision hook auto-creates the Entra app registration, post-provision updates the redirect URI. **If your tenant blocks `Application.ReadWrite.OwnedBy`**, ask your Entra admin to:
1. Create an app registration with redirect URI `https://<your-app>.azurewebsites.net/.auth/login/aad/callback`
2. Enable ID token issuance (Implicit grant)
3. Provide you the client ID
4. Run `azd env set EASY_AUTH_CLIENT_ID <client-id>` then `azd up`

### 5. Set up the alert action group (~5 minutes)

The Bicep deploys a 5xx metric alert and an availability test, but the action group ships with **no receivers** so it doesn't auto-spam an inbox. Add yours:

```bash
RG=$(azd env get-value AZURE_RESOURCE_GROUP)
AG=$(az monitor action-group list -g $RG --query "[0].name" -o tsv)

# Add an email receiver
az monitor action-group update -g $RG -n $AG \
     --add-action email "Ops Email" "ops@yourcompany.com"
```

Or do it through Portal → Monitor → Action Groups. Test the alert by deliberately triggering a 5xx on `/api/run` with a malformed payload.

### 6. Wire up GitHub Actions for CI/CD (~15 minutes)

If you want push-to-deploy:

1. **Create federated credentials** for the GitHub repo:
   ```bash
   az ad app federated-credential create \
        --id <app-reg-id> \
        --parameters '{
          "name":"github-main",
          "issuer":"https://token.actions.githubusercontent.com",
          "subject":"repo:<owner>/<repo>:ref:refs/heads/main",
          "audiences":["api://AzureADTokenExchange"]
        }'
   ```
2. **Set repo variables and secrets** per the table in [Deploying via GitHub Actions](#deploying-via-github-actions).
3. **Create the GitHub Environments**: Settings → Environments → create `staging` and `production`.
4. **Add required reviewers** to `production` so the deploy gate is enforced.
5. Push a no-op commit and watch the pipeline run end-to-end.

### 7. Customer-specific configuration

Before sharing with end users, customize these to match your business:

| Setting | Where | Default | What to change |
|---------|-------|---------|----------------|
| Vendor name | App Service env `VENDOR_NAME` | `Hercules` | Your vendor / brand label |
| Vendor sheet name | App Service env `VENDOR_SHEET_NAME` | `Hercules Vendor Data` | The sheet name in uploaded workbooks |
| Analysis thresholds | `config.py` (`AnalysisConfig`) | top/bottom 5, WOS 20, chase 4w | Tune to your business cadence |
| CORS origins | App Service env `CORS_ORIGINS` | (empty = same-origin only) | Comma-separated list of frontends that need cross-origin access |
| Session TTL | App Service env `SESSION_TTL_SECONDS` | `3600` | Longer if buyers leave the dashboard open |
| In-memory session cap | App Service env `MAX_IN_MEMORY_SESSIONS` | `100` | Raise only if running without Redis at scale |
| Branding (logo, colors, copy) | `web/src/app/` and `web/src/components/` | "Buyer Companion" | Rebrand the UI |

Apply env-var changes with:
```bash
az webapp config appsettings set -g $RG -n $(azd env get-value APP_SERVICE_NAME) \
     --settings VENDOR_NAME=YourBrand
```

### 8. Production hardening (optional but recommended)

These are not blockers but raise the SLA grade:

| Step | Effort | Benefit |
|------|--------|---------|
| Move from B1 → P1v3 App Service plan | 5 min | Better CPU + autoscale headroom |
| Switch Redis SKU `Basic` → `Standard` | 5 min | 99.9% SLA + replication |
| Enable Storage GRS instead of LRS | 5 min | Geo-redundant backups |
| Lock down public network access on Storage / Key Vault to Private Endpoints | ~1 hour | Removes public-internet exposure of data plane |
| Set up budget alert in Cost Management | 5 min | Avoid surprise bills |
| Add a custom domain + Front Door (or App Service custom domain + Managed Cert) | ~30 min | Branded URL + WAF |
| Run a load test (`k6 run loadtest.js` or Azure Load Testing service) | 1–2 hours | Validate your concurrency assumptions |

### 9. Day-2 operations

| Task | Command / Where |
|------|----------------|
| View live logs | `az webapp log tail -g $RG -n $(azd env get-value APP_SERVICE_NAME)` |
| Query App Insights for errors | Portal → App Insights → Logs → `traces \| where severityLevel >= 3` |
| Check the availability test | Portal → App Insights → Availability |
| Tear it all down | `azd down --purge` (purges Key Vault and AI Services soft-delete too) |
| Rotate the API key | `azd env set API_KEY <new-value>` then `azd deploy` |
| Update to a new version | `git pull && azd deploy` |

### 10. Total time estimate

| Path | Realistic time |
|------|---------------|
| Demo / POC (steps 1–3 only) | **~30 minutes** |
| Pilot (steps 1–5) | **~1 hour** |
| Production with CI/CD (steps 1–7) | **~2 hours** |
| Production hardened (steps 1–8) | **~half day** |

---

## Local Development

### Prerequisites
- Python 3.12+ with pip
- Node.js 20+ with npm
- Azure CLI (`az login` for Entra ID auth)

### Quick Start

```bash
# 1. Install Python dependencies
pip install -r requirements.txt

# 2. Start the API server
export FOUNDRY_BASE_URL="https://generaluse-5255-resource.services.ai.azure.com/api/projects/generaluse-5255/openai/v1"
export OPENAI_MODEL="gpt-4o"
python api.py
# → API running at http://localhost:8788

# 3. In another terminal, start the frontend
cd web
npm install
npx next dev --port 3002
# → UI at http://localhost:3002

# 4. (Optional) Run the CLI directly
python cli.py "../Synthetic Merchant Excel Workbook_TESTcopy.xlsx" --verbose
```

### CLI Output

The CLI produces files in `./output/`:
- `Hercules_Action_Sheets_<timestamp>.xlsx` — per-subcategory action sheets
- `ranked_data_<timestamp>.xlsx` — full analysis audit trail
- `email_drafts_<timestamp>.json` — drafted communications

---

## Running Tests

**Backend (38 tests, all passing as of v3.2):**

```bash
pip install -r requirements.txt
pip install -r requirements-dev.txt
python -m pytest tests/ -v
```

Coverage:
- `tests/test_analysis.py` (8) — ranker, chase, RTV/markdown, rollup, action sheets
- `tests/test_api.py` (17) — health/ready, upload validation (extension/magic bytes/size/path traversal), rate limit envelope, `X-Request-Id` echo, API key enforcement, `/api/v1/*` aliases, per-tenant isolation, tenant-id sanitization, LRU eviction, JSON log formatter
- `tests/test_config.py` (4) — env-var defaults, AI flag detection
- `tests/test_storage.py` (6) — local-vs-blob mode, save/get round-trips

**Frontend (Vitest + jsdom):**

```bash
cd web
npm install
npm test
```

**CI runs the full suite + `tsc --noEmit`** on every push to `main` via the `test` job in `.github/workflows/deploy.yml`. Failures block both staging and production deploys.

---

## License

This project is released under the [MIT License](LICENSE) — Copyright (c) 2026 Kim Yoma.

You are free to use, modify, distribute, and relicense (for derivative works) this code, including for commercial purposes. The only requirement is preserving the copyright notice in source distributions.

### Third-party licenses

The dependency tree is overwhelmingly permissive (MIT / ISC / Apache-2.0 / BSD). A full audit of the production tree finds:

| Type | Count | Notes |
|------|-------|-------|
| MIT | 42 | Most of npm + Python ecosystem |
| ISC | 14 | Functionally equivalent to MIT |
| Apache-2.0 | 4 | Includes Microsoft Azure SDKs and `python-multipart` |
| BSD-3-Clause | 3 | Includes `uvicorn`, `python-dotenv` |
| 0BSD / MIT-AND-ISC | 2 | Permissive |
| Apache-2.0 AND LGPL-3.0-or-later | 1 | `@img/sharp-win32-x64` (libvips). Used via dynamic linking and only at build time — LGPL §4 explicitly permits this in proprietary apps. |
| CC-BY-4.0 | 1 | `caniuse-lite` — a build-time data file (browser support tables), not code. Attribution to data source only. |

**No GPL/AGPL anywhere.** No license requires source disclosure for derivative works.

### Customer-environment notes

- **Azure OpenAI / gpt-4o usage** is governed by the customer's Azure subscription Microsoft Customer Agreement and Azure OpenAI Service terms (no training on your data, regional residency commitments). It's not affected by the MIT license on this code.
- **App Insights telemetry** flows to a Log Analytics workspace in the customer's own subscription. Customers should disclose this in their internal privacy notice.

---

## Design Decisions

1. **Deterministic analysis, AI for communication:** All financial calculations (chase qty,
   markdown %, $ impact) use Python code. gpt-4o is only used for drafting emails and
   answering chat questions. This ensures auditability and consistency.

2. **Server-side markdown stripping:** Despite strong system prompts, LLMs occasionally
   produce `**bold**` text. The `_strip_markdown()` function in both `api.py` and `comms.py`
   removes any markdown artifacts before returning responses.

3. **Static frontend served from API:** Instead of a separate Node.js App Service (which
   required expensive Oryx builds on B1), the Next.js app is exported as static HTML and
   served directly from FastAPI's static file handler. One deployment, one app service.

4. **Entra ID with per-request tokens:** The `auth.py` module uses a custom `httpx.Auth`
   handler that acquires a fresh token for each API call, avoiding token expiry issues
   during long pipeline runs.

5. **Smart fallback chat:** When the AI endpoint is unavailable, the chat falls back to
   keyword-based data lookups from stored pipeline results, so users always get
   data-driven answers.

6. **Conditional UI:** Chase order charts are hidden when chase opportunities = 0,
   avoiding confusing empty visualizations.
