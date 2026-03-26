"""Tool 4 — Subcategory Rollup for buyer stand-up.

Aggregates chase, RTV, and markdown actions into a compact
one-row-per-subcategory summary table.
"""

from __future__ import annotations

import pandas as pd


def build_rollup(
    chase_df: pd.DataFrame,
    rtv_md_df: pd.DataFrame,
) -> pd.DataFrame:
    """Aggregate chase and RTV/markdown data into a subcategory summary.

    Returns:
        DataFrame with one row per subcategory:
          Chase SKUs, Total Chase Units, Est. GM$ Uplift,
          RTV SKUs, RTV Units OH, RTV $ Recovered,
          Markdown SKUs, Est. MD $ Loss, Avg Weeks to Clear.
    """
    rows: list[dict] = []

    # Collect all subcategories from both sources
    subcats = set()
    if not chase_df.empty:
        subcats.update(chase_df["Subcategory"].unique())
    if not rtv_md_df.empty:
        subcats.update(rtv_md_df["Subcategory"].unique())

    for subcat in sorted(subcats):
        row: dict = {"Subcategory": subcat}

        # ----- Chase metrics -----
        if not chase_df.empty:
            sc = chase_df[chase_df["Subcategory"] == subcat]
            chaseable = sc[sc["4-Week Chase Qty"] > 0] if "4-Week Chase Qty" in sc.columns else sc.iloc[0:0]
            row["Chase SKUs"] = len(chaseable)
            row["Total Chase Units"] = int(chaseable["4-Week Chase Qty"].sum()) if not chaseable.empty else 0
            row["Est. GM$ Uplift"] = round(chaseable["GM$ Contribution"].sum(), 2) if not chaseable.empty else 0
        else:
            row["Chase SKUs"] = 0
            row["Total Chase Units"] = 0
            row["Est. GM$ Uplift"] = 0

        # ----- RTV metrics -----
        if not rtv_md_df.empty:
            sr = rtv_md_df[
                (rtv_md_df["Subcategory"] == subcat)
                & (rtv_md_df["Action"].str.contains("RTV", na=False))
            ]
            row["RTV SKUs"] = len(sr)
            row["RTV Units OH"] = int(sr["Units OH"].sum()) if not sr.empty else 0
            # Parse dollar amounts from impact strings
            row["RTV $ Recovered"] = _parse_dollar_sum(sr["Expected $ Impact"]) if not sr.empty else 0
        else:
            row["RTV SKUs"] = 0
            row["RTV Units OH"] = 0
            row["RTV $ Recovered"] = 0

        # ----- Markdown metrics -----
        if not rtv_md_df.empty:
            sm = rtv_md_df[
                (rtv_md_df["Subcategory"] == subcat)
                & (rtv_md_df["Action"].str.contains("Markdown", na=False))
            ]
            row["Markdown SKUs"] = len(sm)
            row["Est. MD $ Loss"] = _parse_dollar_sum(sm["Expected $ Impact"]) if not sm.empty else 0
            row["Avg Weeks to Clear"] = _parse_weeks_avg(sm["Time to Clear"]) if not sm.empty else 0
        else:
            row["Markdown SKUs"] = 0
            row["Est. MD $ Loss"] = 0
            row["Avg Weeks to Clear"] = 0

        rows.append(row)

    return pd.DataFrame(rows)


def _parse_dollar_sum(series: pd.Series) -> float:
    """Extract numeric dollar values from strings like '$1,200 recovered' or '-$970 margin loss'."""
    total = 0.0
    for val in series.dropna():
        cleaned = val.replace("$", "").replace(",", "")
        # Find the numeric part
        num_str = ""
        for ch in cleaned:
            if ch.isdigit() or ch in ".-":
                num_str += ch
            elif num_str:
                break
        if num_str:
            total += float(num_str)
    return round(total, 2)


def _parse_weeks_avg(series: pd.Series) -> float:
    """Extract average weeks from strings like '12 weeks'."""
    values = []
    for val in series.dropna():
        parts = val.split()
        if parts and parts[0].replace(".", "").isdigit():
            values.append(float(parts[0]))
    return round(sum(values) / len(values), 1) if values else 0
