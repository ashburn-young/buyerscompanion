"""Azure Function triggers for the Buyer Companion Agent.

Provides three entry points:
  1. Timer trigger  — runs the Monday review on a weekly schedule (Sunday 11 PM ET)
  2. HTTP trigger   — on-demand execution via REST call or Teams webhook
  3. HTTP trigger   — conversational chat endpoint for follow-up questions
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

import azure.functions as func

from config import AppConfig
from orchestrator import run_monday_review

app = func.FunctionApp()
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 1. Timer Trigger — Weekly scheduled run (Sunday 11 PM ET / Monday 4 AM UTC)
# ---------------------------------------------------------------------------
@app.timer_trigger(
    schedule="0 0 4 * * 1",   # Every Monday at 04:00 UTC (Sunday 11 PM ET)
    arg_name="timer",
    run_on_startup=False,
)
def monday_review_scheduled(timer: func.TimerRequest) -> None:
    """Run the full Monday review pipeline on a weekly schedule."""
    logger.info("Scheduled Monday review triggered.")

    config = AppConfig.from_env()
    data_path = config.data_source_path
    if not data_path:
        logger.error("DATA_SOURCE_PATH not configured.")
        return

    try:
        result = run_monday_review(
            workbook_path=data_path,
            output_dir=Path("/tmp/buyer-companion/output"),
            config=config,
        )
        logger.info("Scheduled run complete: %s", json.dumps(result.summary_dict()))

        # Post summary to Teams webhook if configured
        if config.teams_webhook_url:
            _post_teams_summary(config.teams_webhook_url, result.summary_dict())

    except Exception:
        logger.exception("Scheduled Monday review failed.")


# ---------------------------------------------------------------------------
# 2. HTTP Trigger — On-demand execution
# ---------------------------------------------------------------------------
@app.route(route="review", methods=["POST"], auth_level=func.AuthLevel.FUNCTION)
def monday_review_on_demand(req: func.HttpRequest) -> func.HttpResponse:
    """Run the Monday review pipeline on demand.

    Request body (JSON):
      {
        "workbook_path": "path/to/workbook.xlsx",    // optional, uses DATA_SOURCE_PATH if omitted
        "sheet_name": "Hercules Vendor Data"          // optional
      }
    """
    logger.info("On-demand Monday review triggered.")

    try:
        body = req.get_json() if req.get_body() else {}
    except ValueError:
        body = {}

    config = AppConfig.from_env()
    workbook_path = body.get("workbook_path") or config.data_source_path
    sheet_name = body.get("sheet_name", "Hercules Vendor Data")

    if not workbook_path:
        return func.HttpResponse(
            json.dumps({"error": "No workbook_path provided and DATA_SOURCE_PATH not set."}),
            status_code=400,
            mimetype="application/json",
        )

    try:
        result = run_monday_review(
            workbook_path=workbook_path,
            output_dir=Path("/tmp/buyer-companion/output"),
            config=config,
            sheet_name=sheet_name,
        )
        return func.HttpResponse(
            json.dumps(result.summary_dict(), indent=2),
            status_code=200,
            mimetype="application/json",
        )
    except FileNotFoundError as e:
        return func.HttpResponse(
            json.dumps({"error": str(e)}),
            status_code=404,
            mimetype="application/json",
        )
    except Exception as e:
        logger.exception("On-demand review failed.")
        return func.HttpResponse(
            json.dumps({"error": f"Pipeline failed: {e}"}),
            status_code=500,
            mimetype="application/json",
        )


# ---------------------------------------------------------------------------
# 3. HTTP Trigger — Chat endpoint for follow-up questions
# ---------------------------------------------------------------------------
@app.route(route="chat", methods=["POST"], auth_level=func.AuthLevel.FUNCTION)
def buyer_chat(req: func.HttpRequest) -> func.HttpResponse:
    """Handle conversational follow-up questions about the latest review.

    Request body (JSON):
      {
        "question": "Why is SKU HRC-W-10004 flagged for RTV?",
        "workbook_path": "path/to/workbook.xlsx"   // optional
      }
    """
    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse(
            json.dumps({"error": "Invalid JSON body."}),
            status_code=400,
            mimetype="application/json",
        )

    question = body.get("question", "").strip()
    if not question:
        return func.HttpResponse(
            json.dumps({"error": "No question provided."}),
            status_code=400,
            mimetype="application/json",
        )

    config = AppConfig.from_env()

    if not config.has_ai:
        return func.HttpResponse(
            json.dumps({"error": "AI endpoint not configured for chat."}),
            status_code=503,
            mimetype="application/json",
        )

    from auth import get_openai_client

    client = get_openai_client(config)

    # Load data context for grounding
    workbook_path = body.get("workbook_path") or config.data_source_path
    data_context = ""
    if workbook_path and Path(workbook_path).exists():
        try:
            from ingestion import load_vendor_workbook
            from analysis.ranker import rank_top_bottom

            df = load_vendor_workbook(workbook_path)
            ranked = rank_top_bottom(df, config.analysis)
            data_context = f"""
Available data ({len(df)} SKUs, {df['Subcategory'].nunique()} subcategories):
Subcategories: {', '.join(sorted(df['Subcategory'].unique()))}

Top/Bottom ranked sample:
{ranked.head(20).to_string(index=False)}
"""
        except Exception as e:
            data_context = f"(Could not load data: {e})"

    system_prompt = f"""You are the Buyer Companion AI assistant for the Hercules brand.
You help assistant buyers understand their weekly sales data and make merchandising decisions.
Answer questions based on the data provided. Be specific with numbers.
If you don't have enough data to answer, say so.

{data_context}"""

    response = client.chat.completions.create(
        model=config.model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question},
        ],
        temperature=0.3,
        max_tokens=800,
    )

    answer = response.choices[0].message.content
    return func.HttpResponse(
        json.dumps({"question": question, "answer": answer}),
        status_code=200,
        mimetype="application/json",
    )


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------
def _post_teams_summary(webhook_url: str, summary: dict) -> None:
    """Post a summary message to a Teams incoming webhook."""
    import urllib.request

    message = {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": {
                    "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                    "type": "AdaptiveCard",
                    "version": "1.4",
                    "body": [
                        {
                            "type": "TextBlock",
                            "text": "🛍️ Buyer Companion — Monday Review Complete",
                            "weight": "Bolder",
                            "size": "Medium",
                        },
                        {
                            "type": "FactSet",
                            "facts": [
                                {"title": "Data Rows", "value": str(summary.get("data_rows", 0))},
                                {"title": "Subcategories", "value": str(summary.get("subcategories", 0))},
                                {"title": "Chase SKUs", "value": str(summary.get("chase_skus", 0))},
                                {"title": "RTV/MD SKUs", "value": str(summary.get("rtv_md_skus", 0))},
                                {"title": "Emails Drafted", "value": str(summary.get("emails_drafted", 0))},
                            ],
                        },
                        {
                            "type": "TextBlock",
                            "text": "Action sheets and email drafts are ready for review.",
                            "wrap": True,
                        },
                    ],
                },
            }
        ],
    }

    data = json.dumps(message).encode("utf-8")
    req = urllib.request.Request(
        webhook_url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            logger.info("Teams webhook response: %s", resp.status)
    except Exception as e:
        logger.error("Teams webhook post failed: %s", e)
