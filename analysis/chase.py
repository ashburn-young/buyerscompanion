"""Tool 2 — Chase Quantity Calculator for Top-5 SKUs.

For each subcategory's Top-5 SKUs (by Units Sold):
  - Calculates a 4-week chase quantity using trailing weekly run-rate.
  - Assigns A/B/C priority based on GM$ contribution and WOS.
  - Recommends the closest Friday as PO date.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from config import AnalysisConfig


def calculate_chase_orders(
    ranked_df: pd.DataFrame,
    cfg: AnalysisConfig | None = None,
) -> pd.DataFrame:
    """Compute chase order recommendations for all Top-ranked SKUs.

    Args:
        ranked_df: Output of ranker.rank_top_bottom() — must contain
                   a 'Rank Type' column.
        cfg: Analysis thresholds.

    Returns:
        DataFrame with chase order details per subcategory.
    """
    cfg = cfg or AnalysisConfig()
    tops = ranked_df[ranked_df["Rank Type"] == "Top"].copy()

    if tops.empty:
        return pd.DataFrame()

    # Weekly run-rate (using LW Units Sold as proxy for trailing weekly rate)
    if "LW Units Sold" in tops.columns:
        tops["Weekly Run Rate"] = tops["LW Units Sold"]
    else:
        # Fallback: assume ~12-week selling period
        tops["Weekly Run Rate"] = (tops["Units Sold"] / 12).round(0)

    # 4-week chase quantity
    tops["4-Week Chase Qty"] = (
        tops["Weekly Run Rate"] * cfg.chase_weeks
        - (tops["Units OH"] + tops["Units In Transit"])
    ).clip(lower=0).astype(int)

    # GM$ contribution
    tops["GM$ Contribution"] = (
        tops["Total $ Sold"] * tops["Gross Margin %"]
    ).round(2)

    # Priority assignment per subcategory
    def assign_priority(group: pd.DataFrame) -> pd.Series:
        gm_rank = group["GM$ Contribution"].rank(pct=True)
        priorities = []
        for idx in group.index:
            wos = group.loc[idx, "WOS"]
            gm_pct = gm_rank.loc[idx]
            if gm_pct >= 0.67 and wos < cfg.wos_priority_a:
                priorities.append("A")
            elif gm_pct >= 0.33 or wos < cfg.wos_priority_b_upper:
                priorities.append("B")
            else:
                priorities.append("C")
        return pd.Series(priorities, index=group.index)

    tops["Priority"] = tops.groupby("Subcategory", group_keys=False).apply(
        assign_priority, include_groups=False
    )

    # PO date
    tops["PO Date"] = cfg.next_friday().isoformat()

    output_cols = [
        "Subcategory", "SKU", "Item Name", "Priority",
        "4-Week Chase Qty", "PO Date", "WOS",
        "Gross Margin %", "Net Margin %",
        "Units Sold", "GM$ Contribution",
        "Units OH", "Units In Transit",
    ]
    return tops[output_cols].sort_values(
        ["Subcategory", "Priority", "4-Week Chase Qty"],
        ascending=[True, True, False],
    ).reset_index(drop=True)
