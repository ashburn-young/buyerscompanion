"""Tool 5 — Action Sheet Generator.

Produces a multi-tab Excel workbook with one sheet per subcategory,
each containing three sections:
  (A) Top-5 Chase Orders
  (B) Bottom-5 RTV recommendations
  (C) Bottom-5 Markdown recommendations
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils.dataframe import dataframe_to_rows

logger = logging.getLogger(__name__)

# Styling
HEADER_FONT = Font(bold=True, size=11, color="FFFFFF")
HEADER_FILL = PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")
SECTION_FONT = Font(bold=True, size=12, color="2F5496")
PCT_FORMAT = "0.0%"
CURRENCY_FORMAT = "$#,##0.00"


def generate_action_sheets(
    chase_df: pd.DataFrame,
    rtv_md_df: pd.DataFrame,
    rollup_df: pd.DataFrame,
    output_path: str | Path,
) -> Path:
    """Write subcategory action sheets to an Excel workbook.

    Args:
        chase_df: Chase order recommendations (from chase.py).
        rtv_md_df: RTV/markdown recommendations (from rtv_markdown.py).
        rollup_df: Subcategory rollup summary (from rollup.py).
        output_path: Where to save the .xlsx file.

    Returns:
        Path to the written file.
    """
    output_path = Path(output_path)
    wb = Workbook()

    # ---- Summary sheet ----
    ws_summary = wb.active
    ws_summary.title = "Summary"
    _write_section_header(ws_summary, 1, "Subcategory Action Summary")
    if not rollup_df.empty:
        _write_dataframe(ws_summary, rollup_df, start_row=3)

    # ---- Per-subcategory sheets ----
    subcats = set()
    if not chase_df.empty:
        subcats.update(chase_df["Subcategory"].unique())
    if not rtv_md_df.empty:
        subcats.update(rtv_md_df["Subcategory"].unique())

    for subcat in sorted(subcats):
        # Excel sheet names max 31 chars
        safe_name = subcat[:31]
        ws = wb.create_sheet(title=safe_name)
        current_row = 1

        # Section A — Chase Orders
        _write_section_header(ws, current_row, f"(A) TOP-5 CHASE ORDERS — {subcat}")
        current_row += 1
        if not chase_df.empty:
            sc_chase = chase_df[chase_df["Subcategory"] == subcat].drop(columns=["Subcategory"], errors="ignore")
            if not sc_chase.empty:
                current_row = _write_dataframe(ws, sc_chase, start_row=current_row)
            else:
                ws.cell(row=current_row, column=1, value="No chase orders for this subcategory.")
                current_row += 1
        current_row += 2

        # Section B — RTV
        _write_section_header(ws, current_row, f"(B) BOTTOM-5 RETURNS TO VENDOR — {subcat}")
        current_row += 1
        if not rtv_md_df.empty:
            sc_rtv = rtv_md_df[
                (rtv_md_df["Subcategory"] == subcat)
                & (rtv_md_df["Action"].str.contains("RTV", na=False))
            ].drop(columns=["Subcategory"], errors="ignore")
            if not sc_rtv.empty:
                current_row = _write_dataframe(ws, sc_rtv, start_row=current_row)
            else:
                ws.cell(row=current_row, column=1, value="No RTV recommendations for this subcategory.")
                current_row += 1
        current_row += 2

        # Section C — Markdowns
        _write_section_header(ws, current_row, f"(C) BOTTOM-5 MARKDOWNS — {subcat}")
        current_row += 1
        if not rtv_md_df.empty:
            sc_md = rtv_md_df[
                (rtv_md_df["Subcategory"] == subcat)
                & (rtv_md_df["Action"].str.contains("Markdown", na=False))
            ].drop(columns=["Subcategory"], errors="ignore")
            if not sc_md.empty:
                current_row = _write_dataframe(ws, sc_md, start_row=current_row)
            else:
                ws.cell(row=current_row, column=1, value="No markdown recommendations for this subcategory.")
                current_row += 1

        # Auto-width columns
        _autosize_columns(ws)

    _autosize_columns(ws_summary)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(output_path))
    logger.info("Action sheets written to %s", output_path)
    return output_path


def _write_section_header(ws, row: int, title: str) -> None:
    cell = ws.cell(row=row, column=1, value=title)
    cell.font = SECTION_FONT


def _write_dataframe(ws, df: pd.DataFrame, start_row: int) -> int:
    """Write a DataFrame to the worksheet starting at start_row. Returns next empty row."""
    rows = list(dataframe_to_rows(df, index=False, header=True))
    for r_idx, row_data in enumerate(rows):
        for c_idx, value in enumerate(row_data, 1):
            cell = ws.cell(row=start_row + r_idx, column=c_idx, value=value)
            if r_idx == 0:  # Header row
                cell.font = HEADER_FONT
                cell.fill = HEADER_FILL
                cell.alignment = Alignment(horizontal="center")
    return start_row + len(rows)


def _autosize_columns(ws) -> None:
    for col in ws.columns:
        max_len = 0
        col_letter = col[0].column_letter
        for cell in col:
            if cell.value:
                max_len = max(max_len, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = min(max_len + 3, 40)
