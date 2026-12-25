import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request, status, HTTPException
from fastapi.responses import JSONResponse, RedirectResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

import asyncio
import logging
from app.config import settings
from app.database import init_db_pool, close_db_pool, pool
from app.schemas.common import (
    ErrorEnvelope, ErrorDetail,
    current_request_id, current_actor_id, current_client_ip, current_user_agent,
)
from app.routers import auth, reference, leads, customers, properties, sales, management, reports, finance, communications, documents, marketing, listings, admin, calculations, investment, webhooks

logger = logging.getLogger("recrm.scheduler")
_RATE_BUCKETS: dict[str, list[float]] = {}

ADVISORY_LOCK_RESERVATIONS = 9048101
ADVISORY_LOCK_SLA = 9048102

async def reservation_expiry_worker():
    """
    Background worker that runs periodically to check for expiring or expired reservations.
    Protected by PostgreSQL session advisory lock for multi-worker concurrency safety.
    """
    while True:
        try:
            await asyncio.sleep(60)
            if pool:
                async with pool.acquire() as conn:
                    locked = await conn.fetchval("SELECT pg_try_advisory_lock($1)", ADVISORY_LOCK_RESERVATIONS)
                    if locked:
                        try:
                            from app.services.workflow_engine import WorkflowEngine
                            await WorkflowEngine.process_expired_reservations(conn)
                            await WorkflowEngine.process_expired_contracts(conn)
                        finally:
                            await conn.execute("SELECT pg_advisory_unlock($1)", ADVISORY_LOCK_RESERVATIONS)
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.warning(f"Reservation expiry worker error: {e}")

async def sla_escalation_worker():
    """
    Background worker that runs periodically every 60 seconds to evaluate SLA compliance.
    Protected by PostgreSQL session advisory lock for multi-worker concurrency safety.
    """
    while True:
        try:
            await asyncio.sleep(60)
            if pool:
                async with pool.acquire() as conn:
                    locked = await conn.fetchval("SELECT pg_try_advisory_lock($1)", ADVISORY_LOCK_SLA)
                    if locked:
                        try:
                            from app.services.workflow_engine import WorkflowEngine
                            await WorkflowEngine.evaluate_sla_escalations(conn)
                        finally:
                            await conn.execute("SELECT pg_advisory_unlock($1)", ADVISORY_LOCK_SLA)
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.warning(f"SLA escalation worker error: {e}")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize DB Pool and Background Workers
    await init_db_pool()
    # Run immediate check once on startup
    if pool:
        try:
            async with pool.acquire() as conn:
                from app.services.workflow_engine import WorkflowEngine
                await WorkflowEngine.evaluate_sla_escalations(conn)
        except Exception as e:
            logger.warning(f"Initial SLA escalation check error: {e}")

    worker_task = asyncio.create_task(reservation_expiry_worker())
    sla_task = asyncio.create_task(sla_escalation_worker())
    yield
    # Shutdown: Cancel workers & Close DB Pool
    worker_task.cancel()
    sla_task.cancel()
    try:
        await asyncio.gather(worker_task, sla_task, return_exceptions=True)
    except Exception:
        pass
    await close_db_pool()


app = FastAPI(
    title="Real Estate CRM API",
    version="1.0.0",
    description="Production-ready REST API for Saudi Real Estate Brokerage and Property Management platform.",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan
)

# CORS Middleware
_cors_origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()] or ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Correlation / Request ID, Session Token Verification, and Security Headers Middleware
@app.middleware("http")
async def add_correlation_id_and_security_headers(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    actor_id = request.headers.get("X-User-ID")
    auth_header = request.headers.get("Authorization", "")
    raw_token = None
    if auth_header.lower().startswith("bearer "):
        raw_token = auth_header[7:].strip()
    elif request.cookies.get("recrm_session"):
        raw_token = request.cookies.get("recrm_session")
    if raw_token:
        claims = auth.verify_session_token(raw_token)
        if claims and claims.get("sub") and not actor_id:
            actor_id = claims["sub"]
    client_ip = request.client.host if request.client else "127.0.0.1"
    user_agent = request.headers.get("User-Agent")

    # Configurable Sliding-Window Rate Limiter on API & Webhook endpoints
    if request.url.path.startswith("/api/"):
        now_ts = time.time()
        rl_key = f"{client_ip}:{actor_id or 'anon'}"
        hits = [t for t in _RATE_BUCKETS.get(rl_key, []) if now_ts - t < 60.0]
        hits.append(now_ts)
        _RATE_BUCKETS[rl_key] = hits
        custom_cap = request.headers.get("X-RateLimit-Cap")
        eff_cap = int(custom_cap) if (custom_cap and custom_cap.isdigit()) else settings.RATE_LIMIT_PER_MINUTE
        if len(hits) > eff_cap:
            err_body = ErrorEnvelope(
                error=ErrorDetail(
                    code="RATE_LIMITED",
                    message="Too many requests; rate limit exceeded.",
                    request_id=req_id,
                )
            ).model_dump()
            err_body["detail"] = "Too many requests; rate limit exceeded."
            return JSONResponse(status_code=429, content=err_body, headers={"Retry-After": "60", "X-Request-ID": req_id})

    request.state.request_id = req_id
    req_tok = current_request_id.set(req_id)
    act_tok = current_actor_id.set(actor_id)
    ip_tok = current_client_ip.set(client_ip)
    ua_tok = current_user_agent.set(user_agent)
    try:
        response = await call_next(request)
    finally:
        current_request_id.reset(req_tok)
        current_actor_id.reset(act_tok)
        current_client_ip.reset(ip_tok)
        current_user_agent.reset(ua_tok)
    response.headers["X-Request-ID"] = req_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    if request.url.path.startswith("/ui"):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response

HTTP_ERROR_CODE_MAP = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
    500: "INTERNAL_SERVER_ERROR",
    502: "BAD_GATEWAY",
    503: "SERVICE_UNAVAILABLE",
    504: "GATEWAY_TIMEOUT",
}

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    req_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    err_code = HTTP_ERROR_CODE_MAP.get(exc.status_code, f"HTTP_{exc.status_code}")
    msg = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
    error_body = ErrorEnvelope(
        error=ErrorDetail(
            code=err_code,
            message=msg,
            request_id=req_id,
            fields=None,
        )
    ).model_dump()
    # Preserve top-level detail for backward compatibility with existing callers
    error_body["detail"] = exc.detail
    return JSONResponse(status_code=exc.status_code, content=error_body, headers=getattr(exc, "headers", None))

# Standardized Validation Error Handler matching API.md
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    req_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    field_errors = {}
    for err in exc.errors():
        loc = ".".join(str(l) for l in err["loc"] if l != "body")
        msg = err["msg"]
        field_errors.setdefault(loc, []).append(msg)

    error_body = ErrorEnvelope(
        error=ErrorDetail(
            code="VALIDATION_ERROR",
            message="One or more fields are invalid.",
            request_id=req_id,
            fields=field_errors
        )
    ).model_dump()
    error_body["detail"] = exc.errors()
    return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content=error_body)

# Root redirection
@app.get("/", include_in_schema=False)
async def root_redirect():
    return RedirectResponse(url="/docs")

# Health Check
@app.get("/health", tags=["System"])
async def health_check():
    return {"status": "healthy", "service": "recrm-api", "version": "1.0.0", "database": settings.DB_NAME}

# Register v1 Routers
app.include_router(auth.router, prefix=settings.API_PREFIX)
app.include_router(reference.router, prefix=settings.API_PREFIX)
app.include_router(leads.router, prefix=settings.API_PREFIX)
app.include_router(customers.router, prefix=settings.API_PREFIX)
app.include_router(properties.router, prefix=settings.API_PREFIX)
app.include_router(sales.router, prefix=settings.API_PREFIX)
app.include_router(management.router, prefix=settings.API_PREFIX)
app.include_router(reports.router, prefix=settings.API_PREFIX)
app.include_router(reports.global_ux_router, prefix=settings.API_PREFIX)
app.include_router(finance.router, prefix=settings.API_PREFIX)
app.include_router(communications.router, prefix=settings.API_PREFIX)
app.include_router(documents.router, prefix=settings.API_PREFIX)
app.include_router(marketing.router, prefix=settings.API_PREFIX)
app.include_router(listings.router, prefix=settings.API_PREFIX)
app.include_router(admin.router, prefix=settings.API_PREFIX)
app.include_router(admin.rbac_alias_router, prefix=settings.API_PREFIX)
app.include_router(calculations.router, prefix=settings.API_PREFIX)
app.include_router(investment.router, prefix=settings.API_PREFIX)
app.include_router(webhooks.router, prefix=settings.API_PREFIX)
app.include_router(webhooks.saudi_router, prefix=settings.API_PREFIX)

# Mount Static UI prototype
UI_DIR = Path(__file__).resolve().parent.parent.parent / "ui"


@app.get("/favicon.ico", include_in_schema=False)
async def serve_root_favicon_ico():
    ico_path = UI_DIR / "favicon.ico"
    if ico_path.exists():
        return FileResponse(str(ico_path), media_type="image/x-icon", headers={"Cache-Control": "public, max-age=86400"})
    raise HTTPException(status_code=404, detail="Favicon not found")


@app.get("/favicon.svg", include_in_schema=False)
async def serve_root_favicon_svg():
    svg_path = UI_DIR / "favicon.svg"
    if svg_path.exists():
        return FileResponse(str(svg_path), media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})
    raise HTTPException(status_code=404, detail="Favicon SVG not found")


@app.get("/apple-touch-icon.png", include_in_schema=False)
async def serve_root_apple_touch_icon():
    png_path = UI_DIR / "apple-touch-icon.png"
    if png_path.exists():
        return FileResponse(str(png_path), media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})
    raise HTTPException(status_code=404, detail="Apple touch icon not found")


if UI_DIR.exists():
    app.mount("/ui", StaticFiles(directory=str(UI_DIR), html=True), name="ui")

