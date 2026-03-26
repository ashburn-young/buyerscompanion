"""Tool 1 — Top/Bottom SKU Ranker by Subcategory.

For each subcategory, identifies the Top N and Bottom N SKUs
ranked by Units Sold (ties broken by Total $ Sold).
"""

from __future__ import annotations

import pandas as pd

from config import AnalysisConfig

OUTPUT_COLS = [
    "SKU", "Item Name", "Color",
    "Units Sold", "Total $ Sold",
    "Gross Margin %", "Net Margin %",
    "WOS", "Units OH", "Units In Transit",
]


def rank_top_bottom(
    df: pd.DataFrame,
    cfg: AnalysisConfig | None = None,
) -> pd.DataFrame:
    """Return a DataFrame of Top-N and Bottom-N SKUs per subcategory.

    Columns added:
      - Rank Type  ("Top" | "Bottom")
      - Rank       (1-based within group)
    """
    cfg = cfg or AnalysisConfig()
    results: list[pd.DataFrame] = []

    for subcat, group in df.groupby("Subcategory", sort=True):
        sorted_group = group.sort_values(
            ["Units Sold", "Total $ Sold"], ascending=[False, False]
        ).reset_index(drop=True)

        n = len(sorted_group)
        top_n = cfg.top_n
        bot_n = cfg.bottom_n

        if n < (top_n + bot_n):
            # Fewer than 10 SKUs — split at median
            mid = n // 2
            top_n = mid
            bot_n = n - mid

        top = sorted_group.head(top_n).copy()
        top["Rank Type"] = "Top"
        top["Rank"] = range(1, len(top) + 1)

        bottom = sorted_group.tail(bot_n).copy()
        bottom["Rank Type"] = "Bottom"
        bottom["Rank"] = range(1, len(bottom) + 1)

        results.append(top)
        results.append(bottom)

    ranked = pd.concat(results, ignore_index=True)

    return ranked[["Subcategory", "Rank Type", "Rank"] + OUTPUT_COLS]
