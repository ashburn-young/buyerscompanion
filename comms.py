"""Communication drafter — generates manager, planner, and vendor emails using Azure OpenAI."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass

import pandas as pd
from openai import OpenAI

from config import AppConfig
from auth import get_openai_client

logger = logging.getLogger(__name__)


def _strip_markdown(text: str) -> str:
    """Remove markdown bold/italic/header markers from text."""
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    text = re.sub(r'__(.+?)__', r'\1', text)
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
    return text


@dataclass
class DraftedEmail:
    """A drafted email ready for human-in-the-loop review."""

    recipient_type: str   # "manager" | "planner" | "vendor"
    recipient_name: str
    subject: str
    body: str


SYSTEM_PROMPT = """You are an AI assistant for a retail Assistant Buyer.
You draft concise, professional emails summarizing weekly merchandising performance.
Use the data provided to create actionable, well-structured emails.
Format numbers clearly with dollar signs and commas.
Keep the tone professional but direct — buyers value brevity.

CRITICAL FORMATTING RULES (MANDATORY):
- You must NEVER use markdown. No ** for bold, no * for italic, no ## for headers.
- Write everything in plain text only.
- Use numbered lists (1. 2. 3.) for structure.
- Use ALL CAPS for section headers instead of markdown bold.
- This will be pasted into an email client that does not render markdown."""


def create_drafter(config: AppConfig) -> OpenAI | None:
    """Create an OpenAI client authenticated via Entra ID."""
    if not config.has_ai:
        logger.warning("Foundry endpoint not configured — email drafting will use templates.")
        return None

    return get_openai_client(config)


def draft_manager_email(
    rollup_df: pd.DataFrame,
    chase_df: pd.DataFrame,
    rtv_md_df: pd.DataFrame,
    client: OpenAI | None = None,
    config: AppConfig | None = None,
) -> DraftedEmail:
    """Draft the Monday morning briefing email to the Buyer (manager).

    Falls back to a template if Azure OpenAI is not configured.
    """
    config = config or AppConfig()
    summary_text = rollup_df.to_string(index=False) if not rollup_df.empty else "No data."

    if client:
        prompt = f"""Draft a Monday morning merchandising briefing email from the Assistant Buyer
to the Buyer (manager). Include:
1. Top-line summary of this week's review
2. Key chase opportunities (top performers to reorder)
3. Exit actions needed (RTV and markdown recommendations)
4. Talking points for the weekly stand-up

Data:
SUBCATEGORY ROLLUP:
{summary_text}

TOP CHASE ORDERS (sample):
{chase_df.head(10).to_string(index=False) if not chase_df.empty else 'None'}

RTV/MARKDOWN ACTIONS (sample):
{rtv_md_df.head(10).to_string(index=False) if not rtv_md_df.empty else 'None'}

Keep it under 300 words. End with recommended discussion topics for the stand-up."""

        response = client.chat.completions.create(
            model=config.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=1000,
        )
        body = _strip_markdown(response.choices[0].message.content)
    else:
        body = _template_manager_email(rollup_df, chase_df, rtv_md_df)

    return DraftedEmail(
        recipient_type="manager",
        recipient_name="Buyer Manager",
        subject="Monday Review — Hercules Weekly Performance & Action Items",
        body=body,
    )


def draft_planner_email(
    rollup_df: pd.DataFrame,
    chase_df: pd.DataFrame,
    client: OpenAI | None = None,
    config: AppConfig | None = None,
) -> DraftedEmail:
    """Draft email to the Planner with chase quantities affecting OTB."""
    config = config or AppConfig()

    if client:
        prompt = f"""Draft a brief email from the Assistant Buyer to the Planner.
Focus on: chase order quantities that affect Open-to-Buy, and any RTV units freeing up OTB.

CHASE ORDERS:
{chase_df.to_string(index=False) if not chase_df.empty else 'None'}

ROLLUP:
{rollup_df.to_string(index=False) if not rollup_df.empty else 'No data.'}

Keep under 200 words. Be specific about units and dollar amounts."""

        response = client.chat.completions.create(
            model=config.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=600,
        )
        body = _strip_markdown(response.choices[0].message.content)
    else:
        body = _template_planner_email(rollup_df, chase_df)

    return DraftedEmail(
        recipient_type="planner",
        recipient_name="Planner",
        subject="Hercules — Chase Orders & OTB Impact This Week",
        body=body,
    )


def draft_vendor_email(
    vendor_name: str,
    chase_df: pd.DataFrame,
    rtv_md_df: pd.DataFrame,
    client: OpenAI | None = None,
    config: AppConfig | None = None,
) -> DraftedEmail:
    """Draft a sales performance email to a specific vendor."""
    config = config or AppConfig()

    if client:
        prompt = f"""Draft a professional email from the Assistant Buyer to the vendor "{vendor_name}".
Include:
1. Sales performance highlights for their items
2. Any chase/reorder requests
3. Any Return-to-Vendor (RTV) requests with rationale

CHASE ORDERS (this vendor):
{chase_df.to_string(index=False) if not chase_df.empty else 'None'}

RTV/MARKDOWN (this vendor):
{rtv_md_df.to_string(index=False) if not rtv_md_df.empty else 'None'}

Keep under 200 words. Professional and direct."""

        response = client.chat.completions.create(
            model=config.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=600,
        )
        body = _strip_markdown(response.choices[0].message.content)
    else:
        body = _template_vendor_email(vendor_name, chase_df, rtv_md_df)

    return DraftedEmail(
        recipient_type="vendor",
        recipient_name=vendor_name,
        subject=f"Hercules Weekly Sales Update — {vendor_name}",
        body=body,
    )


# ---------------------------------------------------------------------------
# Template fallbacks (no LLM required)
# ---------------------------------------------------------------------------

def _template_manager_email(
    rollup: pd.DataFrame, chase: pd.DataFrame, rtv_md: pd.DataFrame
) -> str:
    total_chase = int(rollup["Total Chase Units"].sum()) if "Total Chase Units" in rollup.columns else 0
    total_rtv = int(rollup["RTV Units OH"].sum()) if "RTV Units OH" in rollup.columns else 0

    lines = [
        "Good morning,",
        "",
        "Here is this week's Monday review for Hercules:",
        "",
        f"CHASE OPPORTUNITIES: {int(rollup['Chase SKUs'].sum()) if 'Chase SKUs' in rollup.columns else 0} SKUs flagged across "
        f"{len(rollup)} subcategories, totaling {total_chase:,} units.",
        "",
        f"RTV RECOMMENDATIONS: {int(rollup['RTV SKUs'].sum()) if 'RTV SKUs' in rollup.columns else 0} SKUs recommended for return, "
        f"{total_rtv:,} units on hand.",
        "",
        f"MARKDOWN ACTIONS: {int(rollup['Markdown SKUs'].sum()) if 'Markdown SKUs' in rollup.columns else 0} SKUs flagged for markdown.",
        "",
        "Action sheets are attached with per-subcategory details.",
        "",
        "Stand-up Discussion Topics:",
        "1. A-priority chase orders needing immediate PO approval",
        "2. Vendor RTV negotiations for long-WOS items",
        "3. Markdown timing for seasonal clearance",
        "",
        "Please review and let me know if you'd like any changes before I proceed.",
        "",
        "Best regards,",
        "Assistant Buyer",
    ]
    return "\n".join(lines)


def _template_planner_email(rollup: pd.DataFrame, chase: pd.DataFrame) -> str:
    total_chase = int(rollup["Total Chase Units"].sum()) if "Total Chase Units" in rollup.columns else 0
    lines = [
        "Hi,",
        "",
        "Here are this week's chase order quantities for Hercules that may affect OTB:",
        "",
        f"Total chase units across all subcategories: {total_chase:,}",
        "",
        "Please see the attached action sheets for per-subcategory breakdowns.",
        "Let me know if these align with the current inventory plan.",
        "",
        "Thanks,",
        "Assistant Buyer",
    ]
    return "\n".join(lines)


def _template_vendor_email(
    vendor_name: str, chase: pd.DataFrame, rtv_md: pd.DataFrame
) -> str:
    chase_count = len(chase) if not chase.empty else 0
    rtv_items = rtv_md[rtv_md["Action"].str.contains("RTV", na=False)] if not rtv_md.empty else pd.DataFrame()

    lines = [
        f"Dear {vendor_name} Team,",
        "",
        "Please find attached this week's sales performance update for Hercules.",
        "",
    ]
    if chase_count > 0:
        lines.append(f"We have {chase_count} SKU(s) performing well that we'd like to reorder. ")
        lines.append("Please confirm availability and lead times for the attached chase order list.")
        lines.append("")

    if not rtv_items.empty:
        lines.append(f"We also have {len(rtv_items)} SKU(s) with high weeks of supply that we'd like to discuss ")
        lines.append("returning to free up inventory dollars. Details are in the attached action sheet.")
        lines.append("")

    lines.extend([
        "Please let us know your availability for a call this week.",
        "",
        "Best regards,",
        "Assistant Buyer — Hercules",
    ])
    return "\n".join(lines)
