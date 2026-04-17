"""Data ingestion module — reads vendor worksheets into a validated DataFrame."""

from __future__ import annotations

import logging
import os
from pathlib import Path

import pandas as pd

from config import EXPECTED_COLUMNS

logger = logging.getLogger(__name__)


class DataValidationError(Exception):
    """Raised when the ingested data fails schema or quality checks."""


def load_vendor_workbook(
    path: str | Path,
    sheet_name: str | None = None,
) -> pd.DataFrame:
    """Load an Excel vendor worksheet and return a validated DataFrame.

    Args:
        path: Path to the .xlsx file.
        sheet_name: Worksheet tab to read. Falls back to VENDOR_SHEET_NAME env,
            then "Hercules Vendor Data" for backward compatibility.
    """
    resolved_sheet = sheet_name or os.environ.get("VENDOR_SHEET_NAME", "Hercules Vendor Data")
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Workbook not found: {path}")

    df = pd.read_excel(path, sheet_name=resolved_sheet, engine="openpyxl")
    logger.info("Loaded %d rows from '%s' [%s]", len(df), resolved_sheet, path.name)

    # Strip whitespace from column names
    df.columns = [c.strip() for c in df.columns]

    # Validate required columns
    missing = [c for c in EXPECTED_COLUMNS if c not in df.columns]
    if missing:
        raise DataValidationError(f"Missing columns: {missing}")

    if df.empty:
        raise DataValidationError("Workbook contains no data rows.")

    # Coerce numeric columns
    numeric_cols = [
        "Cost", "Retail Price", "Avg Sales Price",
        "LW Units Sold", "Units Sold", "LW $ Sold", "Total $ Sold",
        "Units OH", "Units In Transit", "Total Units",
        "WOS", "Gross Margin %", "Net Margin %",
        "Sell-Through Rate %", "Return Rate %",
    ]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Flag rows with critical nulls
    critical = ["SKU", "Subcategory", "Units Sold", "Units OH"]
    bad_rows = df[df[critical].isna().any(axis=1)]
    if len(bad_rows) > 0:
        logger.warning(
            "%d rows have missing critical values (SKU/Subcategory/Units Sold/Units OH) — dropping.",
            len(bad_rows),
        )
        df = df.dropna(subset=critical)

    # Normalize percentage columns that might be stored as 0–100 vs 0–1
    for pct_col in ["Gross Margin %", "Net Margin %", "Sell-Through Rate %", "Return Rate %"]:
        if df[pct_col].max() > 1.0:
            df[pct_col] = df[pct_col] / 100.0

    logger.info("Validated %d clean rows across %d subcategories.",
                len(df), df["Subcategory"].nunique())
    return df
