"""FastAPI backend — exposes the buyer companion pipeline as REST endpoints."""

import hashlib
import json
import logging
import os
import sys
import threading
import tempfile
import uuid
from collections import OrderedDict
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

# Ensure the app directory is in Python path
_app_dir = str(Path(__file__).parent)
if _app_dir not in sys.path:
    sys.path.insert(0, _app_dir)

from fastapi import FastAPI, HTTPException, UploadFile, File, Request, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from starlette.responses import JSONResponse

from analysis.ranker import rank_top_bottom
from analysis.chase import calculate_chase_orders
from analysis.rtv_markdown import recommend_rtv_markdown
from analysis.rollup import build_rollup
from analysis.action_sheets import generate_action_sheets
from comms import _strip_markdown
from config import AnalysisConfig, AppConfig
from ingestion import load_vendor_workbook
from storage import save_upload, get_upload_path, save_action_sheet, get_action_sheet_path

# ── Logging & Monitoring ──────────────────────────────────────────────────────
_LOG_FORMAT = os.environ.get("LOG_FORMAT", "text").lower()


class _JsonLogFormatter(logging.Formatter):
    """Minimal JSON log formatter — stdlib-only, no extra deps.

    Emits one JSON object per line with timestamp, level, logger, message,
    and optional request_id / tenant_id when set via LogRecord attributes.
    """

    def format(self, record: logging.LogRecord) -> str:  # noqa: D401 - stdlib contract
        payload: dict = {
            "timestamp": datetime.utcfromtimestamp(record.created).isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for attr in ("request_id", "tenant_id", "duration_ms"):
            val = getattr(record, attr, None)
            if val is not None:
                payload[attr] = val
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


if _LOG_FORMAT == "json":
    _root_handler = logging.StreamHandler()
    _root_handler.setFormatter(_JsonLogFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[_root_handler], force=True)
else:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

# Application Insights (optional — set APPLICATIONINSIGHTS_CONNECTION_STRING)
_ai_conn = os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING")
if _ai_conn:
    _ai_handler = None
    try:
        from opencensus.ext.azure.log_exporter import AzureLogHandler
        _ai_handler = AzureLogHandler(connection_string=_ai_conn)
        # opencensus-ext-azure (deprecated) can leave Handler.lock unset on Python 3.13,
        # which crashes logging with "NoneType object does not support the context manager protocol".
        _ai_handler.createLock()
        logger.addHandler(_ai_handler)
        logger.info("Application Insights logging enabled")
    except Exception as _ai_err:  # noqa: BLE001 - never let telemetry setup crash the app
        # Remove the (possibly broken) handler so it can't crash subsequent logging, and
        # report via print to avoid routing this message through the bad handler.
        if _ai_handler is not None:
            try:
                logger.removeHandler(_ai_handler)
            except Exception:  # noqa: BLE001
                pass
        print(f"Application Insights logging disabled: {_ai_err}", flush=True)

# ── Configuration ─────────────────────────────────────────────────────────────
VENDOR_NAME = os.environ.get("VENDOR_NAME", "Hercules")
MAX_UPLOAD_SIZE = 50 * 1024 * 1024  # 50 MB

DEFAULT_WORKBOOK = str(Path(__file__).parent / "data.xlsx")
if not Path(DEFAULT_WORKBOOK).exists():
    logger.warning("Default workbook not found at %s", DEFAULT_WORKBOOK)

# ── Rate Limiting ─────────────────────────────────────────────────────────────
limiter = Limiter(key_func=get_remote_address)

# ── App Setup ─────────────────────────────────────────────────────────────────
app = FastAPI(title="Buyer Companion Agent API", version="3.2")
app.state.limiter = limiter

@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded. Try again later."})

# CORS: default to empty (same-origin only) in production; opt-in to dev origins via env
_cors_env = os.environ.get("CORS_ORIGINS", "").strip()
_cors_origins = [o.strip() for o in _cors_env.split(",") if o.strip()]
if _cors_origins:
    # Safety: browsers reject "*" with credentials. Refuse to start in that config.
    if "*" in _cors_origins:
        logger.error(
            "CORS_ORIGINS contains '*' which is unsafe with credentials=True. "
            "Either list explicit origins or leave CORS_ORIGINS empty."
        )
        raise RuntimeError("CORS_ORIGINS cannot contain '*' when credentials are allowed.")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Request-Id", "X-Tenant-Id", "X-Api-Key"],
    )
    logger.info("CORS enabled for origins: %s", _cors_origins)


# ── Request ID middleware ────────────────────────────────────────────────────
@app.middleware("http")
async def add_request_id(request: Request, call_next):
    rid = request.headers.get("X-Request-Id") or uuid.uuid4().hex
    request.state.request_id = rid
    response = await call_next(request)
    response.headers["X-Request-Id"] = rid
    return response


# ── Optional API key auth (used when EasyAuth is not enabled) ────────────────
_API_KEY = os.environ.get("API_KEY", "").strip()


def require_api_key(x_api_key: str = Header(default="", alias="X-Api-Key")):
    """Enforce API key when API_KEY env var is set. No-op otherwise."""
    if not _API_KEY:
        return
    if not x_api_key or x_api_key != _API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing API key.")

# ── Session Store (thread-safe, Redis-ready, bounded LRU in-memory) ───────────
_MAX_IN_MEMORY_SESSIONS = int(os.environ.get("MAX_IN_MEMORY_SESSIONS", "100"))
_store: "OrderedDict[str, dict]" = OrderedDict()
_store_lock = threading.RLock()

_redis_url = os.environ.get("REDIS_URL")
_redis_client = None
if _redis_url:
    try:
        import redis
        _redis_client = redis.from_url(_redis_url, decode_responses=False)
        _redis_client.ping()
        logger.info("Redis session store connected")
    except Exception as e:
        logger.warning("Redis unavailable (%s), using in-memory store", e)
        _redis_client = None


_SESSION_TTL = int(os.environ.get("SESSION_TTL_SECONDS", "3600"))


def _resolve_tenant(request: Request | None) -> str:
    """Return a stable tenant key for the current request.

    Resolution order (first non-empty wins):
      1. X-Tenant-Id header (explicit multi-tenant clients)
      2. EasyAuth principal ID (from X-MS-CLIENT-PRINCIPAL-ID)
      3. SHA-256(API_KEY)[:16] (single-tenant API-key deploys)
      4. "default" (fallback for local/demo)
    """
    if request is None:
        return "default"
    tid = (request.headers.get("X-Tenant-Id") or "").strip()
    if tid:
        # Defensive: limit length and charset to avoid key-space abuse
        return "".join(c for c in tid if c.isalnum() or c in "-_")[:64] or "default"
    principal = (request.headers.get("X-MS-CLIENT-PRINCIPAL-ID") or "").strip()
    if principal:
        return principal[:64]
    if _API_KEY:
        return "k_" + hashlib.sha256(_API_KEY.encode("utf-8")).hexdigest()[:16]
    return "default"


def _store_set(key: str, value: dict):
    if _redis_client:
        # Use JSON instead of pickle to eliminate deserialization RCE risk.
        _redis_client.setex(f"buyercomp:{key}", _SESSION_TTL, json.dumps(value, default=str).encode("utf-8"))
    else:
        with _store_lock:
            if key in _store:
                _store.move_to_end(key)
            _store[key] = value
            # Evict oldest entries past the cap (LRU bound)
            while len(_store) > _MAX_IN_MEMORY_SESSIONS:
                _store.popitem(last=False)


def _store_get(key: str) -> dict | None:
    if _redis_client:
        data = _redis_client.get(f"buyercomp:{key}")
        return json.loads(data) if data else None
    else:
        with _store_lock:
            val = _store.get(key)
            if val is not None:
                _store.move_to_end(key)
            return val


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
    """Liveness probe — cheap, no dependency calls. Always returns 200."""
    return {
        "status": "ok",
        "version": "3.2",
        "vendor": VENDOR_NAME,
        "timestamp": datetime.now().isoformat(),
        "storage": "blob" if (os.environ.get("AZURE_STORAGE_CONNECTION_STRING") or os.environ.get("AZURE_STORAGE_ACCOUNT")) else "local",
        "session": "redis" if _redis_client else "memory",
        "ai": bool(os.environ.get("FOUNDRY_BASE_URL")),
    }


@app.get("/api/ready")
def ready():
    """Readiness probe — actively verifies declared dependencies.

    Returns 200 only if every configured backend responds. Missing deps that
    are not configured are reported as 'skipped', not failures.
    """
    checks: dict = {}

    # Redis
    if _redis_client:
        try:
            _redis_client.ping()
            checks["redis"] = "ok"
        except Exception as e:
            checks["redis"] = f"fail: {e.__class__.__name__}"
    else:
        checks["redis"] = "skipped"

    # Blob storage (list container — lightweight)
    if os.environ.get("AZURE_STORAGE_CONNECTION_STRING") or os.environ.get("AZURE_STORAGE_ACCOUNT"):
        try:
            from storage import _get_blob_client
            _get_blob_client("health-probe")  # triggers container ensure
            checks["storage"] = "ok"
        except Exception as e:
            checks["storage"] = f"fail: {e.__class__.__name__}"
    else:
        checks["storage"] = "skipped"

    # AI endpoint (config only — no network call to avoid $)
    checks["ai"] = "configured" if os.environ.get("FOUNDRY_BASE_URL") else "skipped"

    failed = [k for k, v in checks.items() if isinstance(v, str) and v.startswith("fail")]
    status_code = 503 if failed else 200
    return JSONResponse(status_code=status_code, content={"status": "degraded" if failed else "ok", "checks": checks})


_XLSX_MAGIC = b"PK\x03\x04"


@app.post("/api/upload", response_model=None)
@limiter.limit("10/hour")
async def upload_workbook(request: Request, file: UploadFile = File(...), _auth: None = Depends(require_api_key)):
    """Upload a vendor workbook (.xlsx) for analysis.

    Streams the body in chunks, rejecting early if the declared size exceeds
    MAX_UPLOAD_SIZE, and validates the xlsx magic bytes before persisting.
    """
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(400, "Only .xlsx files are accepted.")

    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)  # 1 MB
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_UPLOAD_SIZE:
            raise HTTPException(413, f"File too large (max {MAX_UPLOAD_SIZE // 1024 // 1024}MB).")
        chunks.append(chunk)

    content = b"".join(chunks)
    if len(content) < 4 or not content.startswith(_XLSX_MAGIC):
        raise HTTPException(400, "File is not a valid .xlsx workbook.")

    # Sanitize filename (strip path components, keep only basename)
    safe_filename = Path(file.filename).name
    key = save_upload(safe_filename, content)
    logger.info("Uploaded %s (%d bytes) -> %s", safe_filename, len(content), key)
    return {"path": key, "filename": safe_filename, "size": len(content)}


@app.post("/api/run")
@limiter.limit("20/hour")
def run_pipeline(request: Request, req: RunRequest, _auth: None = Depends(require_api_key)):
    """Execute the full Monday review pipeline."""
    workbook_path = req.workbook_path or DEFAULT_WORKBOOK

    # Resolve uploaded files from storage
    if req.workbook_path:
        workbook_path = get_upload_path(req.workbook_path)

    # Path traversal protection
    resolved = Path(workbook_path).resolve()
    allowed_dirs = [Path(__file__).parent.resolve(), Path(tempfile.gettempdir()).resolve()]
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
    sheet_name = os.environ.get("VENDOR_SHEET_NAME", "Hercules Vendor Data")
    df = load_vendor_workbook(workbook_path, sheet_name=sheet_name)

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
    action_path = output_dir / f"{VENDOR_NAME}_Action_Sheets_{timestamp}.xlsx"
    generate_action_sheets(chase_df, rtv_md_df, rollup_df, action_path)
    action_key = save_action_sheet(str(action_path))

    # Step 7: Draft emails
    drafted_emails = []
    try:
        config = AppConfig.from_env()
        if config.has_ai:
            from comms import create_drafter, draft_manager_email, draft_planner_email, draft_vendor_email
            client = create_drafter(config)
            drafted_emails.append(asdict(draft_manager_email(rollup_df, chase_df, rtv_md_df, client, config)))
            drafted_emails.append(asdict(draft_planner_email(rollup_df, chase_df, client, config)))
            drafted_emails.append(asdict(draft_vendor_email(VENDOR_NAME, chase_df, rtv_md_df, client, config)))
    except Exception as e:
        logger.warning("AI drafting failed: %s", e)

    if not drafted_emails:
        from comms import _template_manager_email, _template_planner_email, _template_vendor_email
        drafted_emails = [
            {"recipient_type": "manager", "recipient_name": "Buyer Manager", "subject": f"Monday Review — {VENDOR_NAME} Weekly Performance", "body": _template_manager_email(rollup_df, chase_df, rtv_md_df)},
            {"recipient_type": "planner", "recipient_name": "Planner", "subject": f"{VENDOR_NAME} — Chase Orders & OTB Impact", "body": _template_planner_email(rollup_df, chase_df)},
            {"recipient_type": "vendor", "recipient_name": VENDOR_NAME, "subject": f"{VENDOR_NAME} Weekly Sales Update", "body": _template_vendor_email(VENDOR_NAME, chase_df, rtv_md_df)},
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
        "action_sheet_path": action_key,
    }

    _store_set(f"latest:{_resolve_tenant(request)}", result)
    return result


@app.get("/api/results")
def get_results(request: Request):
    """Get the latest pipeline results for the calling tenant."""
    result = _store_get(f"latest:{_resolve_tenant(request)}")
    if not result:
        raise HTTPException(404, "No pipeline results. Run the pipeline first.")
    return result


@app.get("/api/download-actions")
def download_actions(request: Request):
    """Download the latest action sheets Excel file for the calling tenant."""
    result = _store_get(f"latest:{_resolve_tenant(request)}")
    if not result or not result.get("action_sheet_path"):
        raise HTTPException(404, "No action sheets available.")
    local_path = get_action_sheet_path(result["action_sheet_path"])
    path = Path(local_path)
    if not path.exists():
        raise HTTPException(404, "Action sheet file not found.")
    return FileResponse(str(path), filename=path.name, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.post("/api/chat")
@limiter.limit("60/hour")
def chat_endpoint(request: Request, req: ChatRequest, _auth: None = Depends(require_api_key)):
    """Chat with the buyer companion about the analysis."""
    tenant = _resolve_tenant(request)
    data_context = _build_chat_context(tenant)

    try:
        config = AppConfig.from_env()
        if not config.has_ai:
            return _fallback_chat(req.question, tenant)

        from auth import get_openai_client
        client = get_openai_client(config)

        messages = [
            {"role": "system", "content": f"""You are the Buyer Companion AI for the {VENDOR_NAME} brand.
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
        return _fallback_chat(req.question, tenant)


def _build_chat_context(tenant: str = "default") -> str:
    r = _store_get(f"latest:{tenant}")
    if not r:
        return "No data. Run the Monday Review first."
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


def _fallback_chat(question: str, tenant: str = "default") -> dict:
    r = _store_get(f"latest:{tenant}")
    if not r:
        return {"answer": "Run the pipeline first to load data, then I can answer your questions."}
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
        return {"answer": f"All {s['total_skus']} SKUs in this dataset are from the {VENDOR_NAME} brand/vendor."}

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


# ── API v1 aliases ────────────────────────────────────────────────────────────
# Stable, versioned paths. The existing /api/* routes remain for backward
# compatibility; new clients should prefer /api/v1/*.
app.add_api_route("/api/v1/health", health, methods=["GET"])
app.add_api_route("/api/v1/ready", ready, methods=["GET"])
app.add_api_route("/api/v1/upload", upload_workbook, methods=["POST"])
app.add_api_route("/api/v1/run", run_pipeline, methods=["POST"])
app.add_api_route("/api/v1/results", get_results, methods=["GET"])
app.add_api_route("/api/v1/download-actions", download_actions, methods=["GET"])
app.add_api_route("/api/v1/chat", chat_endpoint, methods=["POST"])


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
        """Serve static files, fallback to index.html for SPA routing.

        Returns 404 for missing asset-like paths (files with extensions),
        so monitoring tools see real broken links; SPA route fallback is
        reserved for extensionless paths.
        """
        # Reject /api/* — these should be handled by explicit routes only
        if path.startswith("api/") or path == "api":
            raise HTTPException(404, "Not found")

        file_path = (_static_dir / path).resolve()
        if not str(file_path).startswith(str(_static_dir.resolve())):
            raise HTTPException(404, "Not found")

        if file_path.exists() and file_path.is_file():
            return FileResponse(str(file_path))

        # Asset-like request (has extension) → 404 so monitors catch it
        if "." in Path(path).name:
            raise HTTPException(404, "Not found")

        # SPA route fallback
        return HTMLResponse((_static_dir / "index.html").read_text())


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8788)
