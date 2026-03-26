"""Agent Orchestrator — runs the full Monday buyer review pipeline.

This is the main entry point that chains all 5 analysis tools,
generates action sheets, drafts communications, and produces output.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd

from analysis.ranker import rank_top_bottom
from analysis.chase import calculate_chase_orders
from analysis.rtv_markdown import recommend_rtv_markdown
from analysis.rollup import build_rollup
from analysis.action_sheets import generate_action_sheets
from comms import (
    DraftedEmail,
    create_drafter,
    draft_manager_email,
    draft_planner_email,
    draft_vendor_email,
)
from config import AnalysisConfig, AppConfig
from ingestion import load_vendor_workbook

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    """Complete output of a Monday review pipeline run."""

    run_timestamp: str
    data_rows: int
    subcategories: int
    ranked_df: pd.DataFrame
    chase_df: pd.DataFrame
    rtv_md_df: pd.DataFrame
    rollup_df: pd.DataFrame
    action_sheet_path: str | None
    drafted_emails: list[DraftedEmail] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def summary_dict(self) -> dict:
        """Return a JSON-serializable summary of the run."""
        return {
            "run_timestamp": self.run_timestamp,
            "data_rows": self.data_rows,
            "subcategories": self.subcategories,
            "chase_skus": len(self.chase_df) if not self.chase_df.empty else 0,
            "rtv_md_skus": len(self.rtv_md_df) if not self.rtv_md_df.empty else 0,
            "action_sheet_path": self.action_sheet_path,
            "emails_drafted": len(self.drafted_emails),
            "errors": self.errors,
        }


def run_monday_review(
    workbook_path: str | Path,
    output_dir: str | Path | None = None,
    config: AppConfig | None = None,
    sheet_name: str = "Hercules Vendor Data",
) -> PipelineResult:
    """Execute the full Monday review pipeline.

    Steps:
      1. Ingest and validate the vendor workbook
      2. Rank Top/Bottom 5 SKUs per subcategory
      3. Calculate chase orders for Top 5
      4. Recommend RTV/markdown for Bottom 5
      5. Build subcategory rollup summary
      6. Generate action sheet Excel workbook
      7. Draft communications (manager, planner, vendors)

    Args:
        workbook_path: Path to the vendor Excel workbook.
        output_dir: Directory for output files. Defaults to ./output/.
        config: Application configuration.
        sheet_name: Name of the sheet tab to read.

    Returns:
        PipelineResult with all analysis outputs and drafted emails.
    """
    config = config or AppConfig.from_env()
    output_dir = Path(output_dir) if output_dir else Path("output")
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    errors: list[str] = []

    # ── Step 1: Ingest ──
    logger.info("Step 1/7: Ingesting vendor workbook...")
    df = load_vendor_workbook(workbook_path, sheet_name=sheet_name)

    # ── Step 2: Rank ──
    logger.info("Step 2/7: Ranking Top/Bottom SKUs per subcategory...")
    ranked_df = rank_top_bottom(df, config.analysis)
    logger.info("  → %d ranked entries across %d subcategories",
                len(ranked_df), int(ranked_df["Subcategory"].nunique()))

    # ── Step 3: Chase ──
    logger.info("Step 3/7: Calculating chase orders for Top 5...")
    # Merge LW Units Sold into ranked_df for chase calculation
    merge_cols = ["SKU", "LW Units Sold"]
    ranked_with_lw = ranked_df.merge(
        df[merge_cols].drop_duplicates("SKU"), on="SKU", how="left"
    )
    chase_df = calculate_chase_orders(ranked_with_lw, config.analysis)
    chaseable = chase_df[chase_df["4-Week Chase Qty"] > 0] if not chase_df.empty else chase_df
    logger.info("  → %d SKUs with positive chase qty", len(chaseable))

    # ── Step 4: RTV/Markdown ──
    logger.info("Step 4/7: Generating RTV/markdown recommendations for Bottom 5...")
    rtv_md_df = recommend_rtv_markdown(ranked_with_lw, df, config.analysis)
    logger.info("  → %d exit recommendations", len(rtv_md_df))

    # ── Step 5: Rollup ──
    logger.info("Step 5/7: Building subcategory rollup...")
    rollup_df = build_rollup(chase_df, rtv_md_df)
    logger.info("  → %d subcategories summarized", len(rollup_df))

    # ── Step 6: Action Sheets ──
    logger.info("Step 6/7: Generating action sheet workbook...")
    action_sheet_path = output_dir / f"Hercules_Action_Sheets_{timestamp}.xlsx"
    try:
        generate_action_sheets(chase_df, rtv_md_df, rollup_df, action_sheet_path)
    except Exception as e:
        logger.error("Failed to generate action sheets: %s", e)
        errors.append(f"Action sheet generation failed: {e}")
        action_sheet_path = None

    # ── Step 7: Draft Communications ──
    logger.info("Step 7/7: Drafting communications...")
    drafted_emails: list[DraftedEmail] = []
    client = create_drafter(config)

    try:
        drafted_emails.append(
            draft_manager_email(rollup_df, chase_df, rtv_md_df, client, config)
        )
    except Exception as e:
        logger.error("Manager email draft failed: %s", e)
        errors.append(f"Manager email draft failed: {e}")

    try:
        drafted_emails.append(
            draft_planner_email(rollup_df, chase_df, client, config)
        )
    except Exception as e:
        logger.error("Planner email draft failed: %s", e)
        errors.append(f"Planner email draft failed: {e}")

    # Draft vendor emails
    if "Vendor" in rtv_md_df.columns:
        vendors = rtv_md_df["Vendor"].dropna().unique()
    else:
        vendors = ["Hercules"]

    for vendor in vendors:
        try:
            v_chase = chase_df  # all chase orders (single-vendor scenario)
            v_rtv = rtv_md_df[rtv_md_df.get("Vendor", pd.Series()) == vendor] if "Vendor" in rtv_md_df.columns else rtv_md_df
            drafted_emails.append(
                draft_vendor_email(vendor, v_chase, v_rtv, client, config)
            )
        except Exception as e:
            logger.error("Vendor email draft failed for %s: %s", vendor, e)
            errors.append(f"Vendor email draft failed ({vendor}): {e}")

    # ── Save email drafts ──
    drafts_path = output_dir / f"email_drafts_{timestamp}.json"
    with open(drafts_path, "w", encoding="utf-8") as f:
        json.dump(
            [asdict(e) for e in drafted_emails],
            f, indent=2, ensure_ascii=False,
        )
    logger.info("Email drafts saved to %s", drafts_path)

    # ── Save ranked data for audit ──
    ranked_path = output_dir / f"ranked_data_{timestamp}.xlsx"
    with pd.ExcelWriter(ranked_path, engine="openpyxl") as writer:
        ranked_df.to_excel(writer, sheet_name="Ranked SKUs", index=False)
        chase_df.to_excel(writer, sheet_name="Chase Orders", index=False)
        rtv_md_df.to_excel(writer, sheet_name="RTV Markdown", index=False)
        rollup_df.to_excel(writer, sheet_name="Rollup", index=False)

    result = PipelineResult(
        run_timestamp=timestamp,
        data_rows=len(df),
        subcategories=df["Subcategory"].nunique(),
        ranked_df=ranked_df,
        chase_df=chase_df,
        rtv_md_df=rtv_md_df,
        rollup_df=rollup_df,
        action_sheet_path=str(action_sheet_path) if action_sheet_path else None,
        drafted_emails=drafted_emails,
        errors=errors,
    )

    logger.info("Pipeline complete: %s", json.dumps(result.summary_dict(), indent=2))
    return result
