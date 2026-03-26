"""Buyer Companion Agent - Configuration."""

import os
from dataclasses import dataclass, field
from datetime import date, timedelta


@dataclass
class AnalysisConfig:
    """Thresholds and rules for the analysis engine."""

    top_n: int = 5
    bottom_n: int = 5
    chase_weeks: int = 4
    wos_rtv_threshold: float = 20.0
    wos_priority_a: float = 16.0
    wos_priority_b_upper: float = 20.0
    md_pct_high_gm: float = 0.20   # 20% markdown if GM% > 50%
    md_pct_mid_gm: float = 0.25    # 25% markdown if GM% 40-50%
    md_pct_low_gm: float = 0.30    # 30% markdown if GM% < 40%
    gm_high_threshold: float = 0.50
    gm_mid_threshold: float = 0.40
    md_lift_factor: float = 0.40   # expected unit lift from markdown

    @staticmethod
    def next_friday(from_date: date | None = None) -> date:
        """Return the next Friday from the given date."""
        d = from_date or date.today()
        days_ahead = 4 - d.weekday()  # Friday = 4
        if days_ahead <= 0:
            days_ahead += 7
        return d + timedelta(days=days_ahead)


# Expected columns in the vendor worksheet
EXPECTED_COLUMNS = [
    "SKU", "Item Name", "Category", "Subcategory", "Color",
    "Cost", "Retail Price", "Avg Sales Price",
    "LW Units Sold", "Units Sold", "LW $ Sold", "Total $ Sold",
    "Units OH", "Units In Transit", "Total Units",
    "WOS", "Gross Margin %", "Net Margin %",
    "Sell-Through Rate %", "Return Rate %",
]


# Foundry project endpoint — set via FOUNDRY_BASE_URL environment variable
# Example: https://YOUR-RESOURCE.services.ai.azure.com/api/projects/YOUR-PROJECT/openai/v1
DEFAULT_FOUNDRY_BASE_URL = ""


@dataclass
class AppConfig:
    """Application-level configuration loaded from environment."""

    foundry_base_url: str = DEFAULT_FOUNDRY_BASE_URL
    model: str = "gpt-4o"
    graph_client_id: str = ""
    graph_client_secret: str = ""
    graph_tenant_id: str = ""
    buyer_email: str = ""
    manager_email: str = ""
    planner_email: str = ""
    data_source_path: str = ""
    teams_webhook_url: str = ""
    analysis: AnalysisConfig = field(default_factory=AnalysisConfig)

    @classmethod
    def from_env(cls) -> "AppConfig":
        return cls(
            foundry_base_url=os.environ.get("FOUNDRY_BASE_URL", DEFAULT_FOUNDRY_BASE_URL),
            model=os.environ.get("OPENAI_MODEL", "gpt-4o"),
            graph_client_id=os.environ.get("GRAPH_CLIENT_ID", ""),
            graph_client_secret=os.environ.get("GRAPH_CLIENT_SECRET", ""),
            graph_tenant_id=os.environ.get("GRAPH_TENANT_ID", ""),
            buyer_email=os.environ.get("BUYER_EMAIL", ""),
            manager_email=os.environ.get("MANAGER_EMAIL", ""),
            planner_email=os.environ.get("PLANNER_EMAIL", ""),
            data_source_path=os.environ.get("DATA_SOURCE_PATH", ""),
            teams_webhook_url=os.environ.get("TEAMS_WEBHOOK_URL", ""),
        )

    @property
    def has_ai(self) -> bool:
        """Whether AI endpoint is configured."""
        return bool(self.foundry_base_url)
