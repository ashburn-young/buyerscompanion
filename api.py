"""FastAPI backend — exposes the buyer companion pipeline as REST endpoints."""

from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

# Ensure the app directory is in Python path (needed for Azure App Service)
_app_dir = str(Path(__file__).parent)
if _app_dir not in sys.path:
    sys.path.insert(0, _app_dir)

from fastapi import FastAPI, HTTPException, UploadFile, File, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

# Add project root
if _app_dir not in sys.path:
    sys.path.insert(0, _app_dir)

from analysis.ranker import rank_top_bottom
from analysis.chase import calculate_chase_orders
from analysis.rtv_markdown import recommend_rtv_markdown
from analysis.rollup import build_rollup
from analysis.action_sheets import generate_action_sheets
from config import AnalysisConfig, AppConfig
from ingestion import load_vendor_workbook

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Buyer Companion Agent API", version="2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "http://localhost:3000,https://buyercomp-api.azurewebsites.net").split(","),
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

# ── In-memory store for pipeline results ──
import threading
_store: dict = {}
_store_lock = threading.RLock()

DEFAULT_WORKBOOK = str(
    Path(__file__).parent / "data.xlsx"
)

# Fallback to the original location for local dev
if not Path(DEFAULT_WORKBOOK).exists():
    logger.warning("Default workbook not found at %s", DEFAULT_WORKBOOK)


MAX_UPLOAD_SIZE = 50 * 1024 * 1024  # 50 MB


class RunRequest(BaseModel):
    workbook_path: str | None = None
    top_n: int = Field(5, ge=1, le=20)
    bottom_n: int = Field(5, ge=1, le=20)
    wos_rtv_threshold: float = Field(20.0, gt=0, le=100)
    chase_weeks: int = Field(4, ge=1, le=52)


class ChatRequest(BaseModel):
    question: str
    history: list[dict] = []


@app.get("/api/health")
def health():
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


@app.post("/api/upload")
async def upload_workbook(file: UploadFile = File(...)):
    """Upload a vendor workbook (.xlsx) for analysis."""
    if not file.filename or not file.filename.endswith(".xlsx"):
        raise HTTPException(400, "Only .xlsx files are accepted.")
    import tempfile
    upload_dir = Path(tempfile.gettempdir()) / "buyer_companion_uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    dest = upload_dir / f"upload_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    content = await file.read()
    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(413, f"File too large (max {MAX_UPLOAD_SIZE // 1024 // 1024}MB).")
    dest.write_bytes(content)
    logger.info("Uploaded %s (%d bytes) -> %s", file.filename, len(content), dest)
    return {"path": str(dest), "filename": file.filename, "size": len(content)}


@app.post("/api/run")
def run_pipeline(req: RunRequest):
    """Execute the full Monday review pipeline."""
    workbook_path = req.workbook_path or DEFAULT_WORKBOOK

    # Path traversal protection: ensure path is within allowed directories
    resolved = Path(workbook_path).resolve()
    allowed_dirs = [Path(__file__).parent.resolve(), Path(".").resolve()]
    import tempfile
    allowed_dirs.append(Path(tempfile.gettempdir()).resolve())
    if not any(str(resolved).startswith(str(d)) for d in allowed_dirs):
        raise HTTPException(400, "Invalid workbook path.")

    if not resolved.exists():
        raise HTTPException(404, f"Workbook not found: {workbook_path}")

    cfg = AnalysisConfig(
        top_n=req.top_n,
        bottom_n=req.bottom_n,
        wos_rtv_threshold=req.wos_rtv_threshold,
        chase_weeks=req.chase_weeks,
    )

    # Step 1: Ingest
    df = load_vendor_workbook(workbook_path)

    # Step 2: Rank
    ranked_df = rank_top_bottom(df, cfg)

    # Step 3: Chase
    ranked_with_lw = ranked_df.merge(
        df[["SKU", "LW Units Sold"]].drop_duplicates("SKU"), on="SKU", how="left"
    )
    chase_df = calculate_chase_orders(ranked_with_lw, cfg)

    # Step 4: RTV/Markdown
    rtv_md_df = recommend_rtv_markdown(ranked_with_lw, df, cfg)

    # Step 5: Rollup
    rollup_df = build_rollup(chase_df, rtv_md_df)

    # Step 6: Action sheets
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)
    action_path = output_dir / f"Hercules_Action_Sheets_{timestamp}.xlsx"
    generate_action_sheets(chase_df, rtv_md_df, rollup_df, action_path)

    # Step 7: Draft emails
    drafted_emails = []
    try:
        config = AppConfig.from_env()
        if config.has_ai:
            from comms import create_drafter, draft_manager_email, draft_planner_email, draft_vendor_email
            client = create_drafter(config)
            drafted_emails.append(asdict(draft_manager_email(rollup_df, chase_df, rtv_md_df, client, config)))
            drafted_emails.append(asdict(draft_planner_email(rollup_df, chase_df, client, config)))
            drafted_emails.append(asdict(draft_vendor_email("Hercules", chase_df, rtv_md_df, client, config)))
    except Exception as e:
        logger.warning("AI drafting failed: %s", e)

    if not drafted_emails:
        from comms import _template_manager_email, _template_planner_email, _template_vendor_email
        drafted_emails = [
            {"recipient_type": "manager", "recipient_name": "Buyer Manager", "subject": "Monday Review — Hercules Weekly Performance", "body": _template_manager_email(rollup_df, chase_df, rtv_md_df)},
            {"recipient_type": "planner", "recipient_name": "Planner", "subject": "Hercules — Chase Orders & OTB Impact", "body": _template_planner_email(rollup_df, chase_df)},
            {"recipient_type": "vendor", "recipient_name": "Hercules", "subject": "Hercules Weekly Sales Update", "body": _template_vendor_email("Hercules", chase_df, rtv_md_df)},
        ]

    # Compute summary stats
    subcat_sales = (
        df.groupby("Subcategory")
        .agg(
            total_units=("Units Sold", "sum"),
            total_revenue=("Total $ Sold", "sum"),
            avg_gm=("Gross Margin %", "mean"),
            avg_wos=("WOS", "mean"),
            sku_count=("SKU", "count"),
        )
        .reset_index()
        .sort_values("total_units", ascending=False)
    )

    category_revenue = (
        df.groupby(["Category", "Subcategory"])
        .agg(revenue=("Total $ Sold", "sum"), avg_gm=("Gross Margin %", "mean"), sku_count=("SKU", "count"), total_units=("Units Sold", "sum"))
        .reset_index()
    )

    # Inventory position data
    inventory_df = (
        df[["SKU", "Item Name", "Subcategory", "Cost", "Retail Price",
            "Units OH", "Units In Transit", "Total Units", "WOS",
            "Units Sold", "Total $ Sold", "Gross Margin %"]]
        .copy()
    )
    inventory_df["OH $"] = (inventory_df["Units OH"] * inventory_df["Cost"]).round(2)
    inventory_df["In Transit $"] = (inventory_df["Units In Transit"] * inventory_df["Cost"]).round(2)
    inventory_df["Total Inventory $"] = (inventory_df["Total Units"] * inventory_df["Cost"]).round(2)

    result = {
        "timestamp": timestamp,
        "summary": {
            "total_skus": len(df),
            "subcategories": int(df["Subcategory"].nunique()),
            "total_revenue": round(float(df["Total $ Sold"].sum()), 2),
            "avg_gm": round(float(df["Gross Margin %"].mean()), 4),
            "chase_skus": int((chase_df["4-Week Chase Qty"] > 0).sum()) if not chase_df.empty and "4-Week Chase Qty" in chase_df.columns else 0,
            "rtv_skus": int(rtv_md_df["Action"].str.contains("RTV", na=False).sum()) if not rtv_md_df.empty else 0,
            "md_skus": int(rtv_md_df["Action"].str.contains("Markdown", na=False).sum()) if not rtv_md_df.empty else 0,
            "total_chase_units": int(chase_df["4-Week Chase Qty"].sum()) if not chase_df.empty and "4-Week Chase Qty" in chase_df.columns else 0,
            "total_oh_units": int(df["Units OH"].sum()),
            "total_it_units": int(df["Units In Transit"].sum()),
            "total_oh_dollars": round(float((df["Units OH"] * df["Cost"]).sum()), 2),
            "total_it_dollars": round(float((df["Units In Transit"] * df["Cost"]).sum()), 2),
        },
        "ranked": ranked_df.to_dict(orient="records"),
        "chase": chase_df.to_dict(orient="records"),
        "rtv_md": rtv_md_df.to_dict(orient="records"),
        "rollup": rollup_df.to_dict(orient="records"),
        "emails": drafted_emails,
        "subcat_sales": subcat_sales.to_dict(orient="records"),
        "category_revenue": category_revenue.to_dict(orient="records"),
        "inventory": inventory_df.to_dict(orient="records"),
        "action_sheet_path": str(action_path),
    }

    with _store_lock:
        _store["latest"] = result
    return result


@app.get("/api/results")
def get_results():
    """Get the latest pipeline results."""
    if "latest" not in _store:
        raise HTTPException(404, "No pipeline results. Run the pipeline first.")
    return _store["latest"]


@app.get("/api/download-actions")
def download_actions():
    """Download the latest action sheets Excel file."""
    if "latest" not in _store or not _store["latest"].get("action_sheet_path"):
        raise HTTPException(404, "No action sheets available.")
    path = Path(_store["latest"]["action_sheet_path"])
    if not path.exists():
        raise HTTPException(404, "Action sheet file not found.")
    return FileResponse(path, filename=path.name, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.post("/api/chat")
def chat_endpoint(req: ChatRequest):
    """Chat with the buyer companion about the analysis."""
    data_context = _build_chat_context()

    try:
        config = AppConfig.from_env()
        if not config.has_ai:
            return _fallback_chat(req.question)

        from auth import get_openai_client
        client = get_openai_client(config)

        messages = [
            {"role": "system", "content": f"""You are the Buyer Companion AI for the Hercules performance-apparel brand.
You help assistant buyers understand their weekly sales data and make merchandising decisions.

CRITICAL: Never use markdown. No ** or * or ## or __. Plain text only. Use numbered lists for structure.

Answer based ONLY on the data below. Be specific with SKU IDs, dollar amounts, and unit counts.
If the data doesn't have the answer, say so.

{data_context}"""},
            *req.history[-6:],
            {"role": "user", "content": req.question},
        ]

        response = client.chat.completions.create(
            model=config.model,
            messages=messages,
            temperature=0.3,
            max_tokens=1200,
        )
        answer = _strip_markdown(response.choices[0].message.content)
        return {"answer": answer}
    except Exception as e:
        logger.warning("Chat AI failed: %s", e)
        return _fallback_chat(req.question)


def _build_chat_context() -> str:
    if "latest" not in _store:
        return "No data. Run the Monday Review first."
    r = _store["latest"]
    parts = [f"SUMMARY: {json.dumps(r['summary'])}"]

    sales = sorted(r.get("subcat_sales", []), key=lambda x: x.get("total_units", 0), reverse=True)
    if sales:
        lines = ["SUBCATEGORY SALES (by units, descending):"]
        for s in sales:
            lines.append(f"  {s.get('Subcategory','?')}: {int(s.get('total_units',0)):,} units, ${int(s.get('total_revenue',0)):,} revenue, {float(s.get('avg_gm',0)):.1%} avg GM")
        parts.append("\n".join(lines))

    tops = [x for x in r.get("ranked", []) if x.get("Rank Type") == "Top"][:15]
    if tops:
        lines = ["TOP SKUs:"]
        for t in tops:
            lines.append(f"  {t.get('SKU','?')} | {t.get('Item Name','?')} | {t.get('Subcategory','?')} | {int(t.get('Units Sold',0)):,} units | ${int(t.get('Total $ Sold',0)):,} | GM {float(t.get('Gross Margin %',0)):.1%} | WOS {float(t.get('WOS',0)):.1f}")
        parts.append("\n".join(lines))

    bottoms = [x for x in r.get("ranked", []) if x.get("Rank Type") == "Bottom"][:15]
    if bottoms:
        lines = ["BOTTOM SKUs:"]
        for b in bottoms:
            lines.append(f"  {b.get('SKU','?')} | {b.get('Item Name','?')} | {b.get('Subcategory','?')} | {int(b.get('Units Sold',0)):,} units | WOS {float(b.get('WOS',0)):.1f}")
        parts.append("\n".join(lines))

    actions = r.get("rtv_md", [])[:15]
    if actions:
        lines = ["RTV/MARKDOWN ACTIONS:"]
        for a in actions:
            lines.append(f"  {a.get('SKU','?')} | {a.get('Item Name','?')} | {a.get('Action','?')} | OH {int(a.get('Units OH',0)):,} | WOS {float(a.get('WOS',0)):.1f} | {a.get('Expected $ Impact','?')}")
        parts.append("\n".join(lines))

    rollup = r.get("rollup", [])
    if rollup:
        lines = ["ROLLUP:"]
        for rl in rollup:
            lines.append(f"  {rl.get('Subcategory','?')}: Chase={rl.get('Chase SKUs',0)}, RTV={rl.get('RTV SKUs',0)}, MD={rl.get('Markdown SKUs',0)}")
        parts.append("\n".join(lines))

    cat_rev = r.get("category_revenue", [])
    if cat_rev:
        cat_totals: dict = {}
        for cr in cat_rev:
            cat_totals[str(cr.get("Category", "?"))] = cat_totals.get(str(cr.get("Category", "?")), 0) + cr.get("revenue", 0)
        lines = ["CATEGORY REVENUE:"]
        for cat, rev in sorted(cat_totals.items(), key=lambda x: x[1], reverse=True):
            lines.append(f"  {cat}: ${int(rev):,}")
        parts.append("\n".join(lines))

    return "\n\n".join(parts)


def _fallback_chat(question: str) -> dict:
    if "latest" not in _store:
        return {"answer": "Run the pipeline first to load data, then I can answer your questions."}
    r = _store["latest"]
    s = r["summary"]
    q = question.lower()

    if any(w in q for w in ["category", "sold the most", "top category", "best category", "revenue"]):
        cat_totals: dict = {}
        for cr in r.get("category_revenue", []):
            cat_totals[str(cr.get("Category", "?"))] = cat_totals.get(str(cr.get("Category", "?")), 0) + cr.get("revenue", 0)
        sorted_cats = sorted(cat_totals.items(), key=lambda x: x[1], reverse=True)
        total = sum(v for _, v in sorted_cats)
        lines = ["Revenue by category (highest first):"]
        for cat, rev in sorted_cats:
            lines.append(f"  {cat}: ${int(rev):,} ({rev/total*100:.1f}%)" if total else f"  {cat}: ${int(rev):,}")
        return {"answer": "\n".join(lines)}

    if any(w in q for w in ["vendor", "brand", "supplier"]):
        return {"answer": f"All {s['total_skus']} SKUs in this dataset are from the Hercules brand/vendor."}

    if any(w in q for w in ["zero chase", "no chase", "0 chase", "why 0"]):
        return {"answer": "Chase = 0 because current inventory (Units On-Hand + In-Transit) exceeds projected 4-week demand for all top SKUs. The existing pipeline covers near-term sales without new POs."}

    if any(w in q for w in ["top", "best", "performer", "winner"]):
        tops = [x for x in r.get("ranked", []) if x.get("Rank Type") == "Top"][:5]
        lines = ["Top 5 SKUs by units sold:"]
        for t in tops:
            lines.append(f"  {t.get('SKU','?')} - {t.get('Item Name','?')} ({t.get('Subcategory','?')}): {int(t.get('Units Sold',0)):,} units, ${int(t.get('Total $ Sold',0)):,}")
        return {"answer": "\n".join(lines)}

    if any(w in q for w in ["bottom", "worst", "underperform"]):
        bots = [x for x in r.get("ranked", []) if x.get("Rank Type") == "Bottom"][:5]
        lines = ["Bottom 5 SKUs:"]
        for b in bots:
            lines.append(f"  {b.get('SKU','?')} - {b.get('Item Name','?')} ({b.get('Subcategory','?')}): {int(b.get('Units Sold',0)):,} units, WOS {float(b.get('WOS',0)):.1f}")
        return {"answer": "\n".join(lines)}

    if any(w in q for w in ["rtv", "return", "markdown", "exit"]):
        rtv = [a for a in r.get("rtv_md", []) if "RTV" in str(a.get("Action",""))][:3]
        md = [a for a in r.get("rtv_md", []) if "Markdown" in str(a.get("Action",""))][:3]
        lines = [f"{s['rtv_skus']} RTV, {s['md_skus']} markdown recommendations."]
        if rtv:
            lines.append("Top RTV items:")
            for a in rtv:
                lines.append(f"  {a.get('SKU','?')} - WOS {float(a.get('WOS',0)):.1f}, OH {int(a.get('Units OH',0)):,}")
        return {"answer": "\n".join(lines)}

    return {"answer": f"Analysis: {s['total_skus']:,} SKUs, {s['subcategories']} subcategories, ${int(s.get('total_revenue',0)):,} total revenue, {float(s.get('avg_gm',0)):.1%} avg GM. {s['rtv_skus']} RTV + {s['md_skus']} markdown actions. Try asking about top/bottom performers, categories, RTV items, or chase orders."}


# ── Serve static frontend ──
_static_dir = Path(__file__).parent / "static"
if _static_dir.exists():
    # Serve static assets under /_next/ and other paths
    app.mount("/_next", StaticFiles(directory=str(_static_dir / "_next")), name="next-static")

    @app.get("/")
    def serve_index():
        return HTMLResponse((_static_dir / "index.html").read_text())

    @app.get("/{path:path}")
    def serve_static_catch_all(path: str):
        """Serve static files, fallback to index.html for SPA routing."""
        file_path = (_static_dir / path).resolve()
        # Prevent directory traversal
        if not str(file_path).startswith(str(_static_dir.resolve())):
            return HTMLResponse((_static_dir / "index.html").read_text())
        if file_path.exists() and file_path.is_file():
            return FileResponse(str(file_path))
        return HTMLResponse((_static_dir / "index.html").read_text())


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8788)
