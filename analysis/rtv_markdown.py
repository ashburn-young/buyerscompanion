"""Tool 3 — RTV / Markdown Recommender for Bottom-5 SKUs.

Decision logic:
  - WOS >= 20  →  Return to Vendor (RTV)
  - WOS < 20   →  Markdown (20-30% depending on GM%)
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from config import AnalysisConfig


def recommend_rtv_markdown(
    ranked_df: pd.DataFrame,
    full_df: pd.DataFrame,
    cfg: AnalysisConfig | None = None,
) -> pd.DataFrame:
    """Generate RTV or markdown recommendations for Bottom-ranked SKUs.

    Args:
        ranked_df: Output of ranker.rank_top_bottom().
        full_df: Full vendor DataFrame (for LW Units Sold if not on ranked).
        cfg: Analysis thresholds.

    Returns:
        DataFrame with action recommendations per subcategory.
    """
    cfg = cfg or AnalysisConfig()
    bottoms = ranked_df[ranked_df["Rank Type"] == "Bottom"].copy()

    if bottoms.empty:
        return pd.DataFrame()

    # Merge in extra columns from the full dataset if needed
    merge_cols = ["SKU", "Cost", "Retail Price", "LW Units Sold", "Sell-Through Rate %"]
    available = [c for c in merge_cols if c not in bottoms.columns and c in full_df.columns]
    if available:
        bottoms = bottoms.merge(
            full_df[["SKU"] + available].drop_duplicates("SKU"),
            on="SKU", how="left",
        )

    actions = []
    impacts = []
    time_to_clear = []
    md_pcts = []

    for _, row in bottoms.iterrows():
        wos = row.get("WOS", 0) or 0
        gm = row.get("Gross Margin %", 0) or 0
        units_oh = row.get("Units OH", 0) or 0
        cost = row.get("Cost", 0) or 0
        retail = row.get("Retail Price", 0) or 0
        lw_units = row.get("LW Units Sold", 0) or 0

        if wos >= cfg.wos_rtv_threshold:
            actions.append("RTV - Return to Vendor")
            recovered = round(units_oh * cost, 2)
            impacts.append(f"${recovered:,.0f} recovered")
            time_to_clear.append("Immediate (vendor approval required)")
            md_pcts.append(None)
        else:
            # Determine markdown percentage
            if gm > cfg.gm_high_threshold:
                md_pct = cfg.md_pct_high_gm
            elif gm > cfg.gm_mid_threshold:
                md_pct = cfg.md_pct_mid_gm
            else:
                md_pct = cfg.md_pct_low_gm

            md_pcts.append(md_pct)
            actions.append(f"Markdown {int(md_pct * 100)}%")

            margin_loss = round(units_oh * retail * md_pct, 2)
            impacts.append(f"-${margin_loss:,.0f} margin loss")

            # Estimate weeks to clear
            if lw_units > 0:
                boosted_weekly = lw_units * (1 + cfg.md_lift_factor)
                weeks = round(units_oh / boosted_weekly, 1)
                time_to_clear.append(f"{weeks} weeks")
            else:
                time_to_clear.append("N/A (no recent sales)")

    bottoms["Action"] = actions
    bottoms["Expected $ Impact"] = impacts
    bottoms["Time to Clear"] = time_to_clear

    # Add vendor name (from Item Name or hardcode as brand)
    if "Vendor" not in bottoms.columns:
        bottoms["Vendor"] = bottoms["Item Name"].str.extract(r"^(\w+)", expand=False)

    output_cols = [
        "Subcategory", "SKU", "Item Name", "Vendor",
        "Units OH", "Units In Transit", "WOS",
        "Sell-Through Rate %", "Gross Margin %", "Net Margin %",
        "Action", "Expected $ Impact", "Time to Clear",
    ]
    available_cols = [c for c in output_cols if c in bottoms.columns]
    return bottoms[available_cols].sort_values(
        ["Subcategory", "WOS"], ascending=[True, False]
    ).reset_index(drop=True)
