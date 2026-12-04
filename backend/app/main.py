"""CodeMentor AI — FastAPI application entry point."""
import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import auth, execution, learning, mentor, problems, profile, snippets, submissions
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.errors import register_error_handlers
from app.seed.problems import seed_problems
from app.services import sandbox

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("codementor")


def _migrate_sqlite() -> None:
    """Add columns introduced after the DB was first created (SQLite has no ALTER-free magic)."""
    from sqlalchemy import inspect, text

    insp = inspect(engine)
    tables = set(insp.get_table_names())
    # (table, column, sqlite_type, default)
    additions = [
        ("topic_progress", "hints_used", "INTEGER", "0"),
        ("topic_progress", "errors_count", "INTEGER", "0"),
    ]
    with engine.begin() as conn:
        for table, column, coltype, default in additions:
            if table not in tables:
                continue
            existing = {c["name"] for c in insp.get_columns(table)}
            if column not in existing:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {coltype} DEFAULT {default}"))


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    _migrate_sqlite()
    with SessionLocal() as db:
        added = seed_problems(db)
        if added:
            log.info("Seeded %d practice problems", added)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    if not settings.ai_configured:
        log.warning("OLLAMA_BASE_URL/OLLAMA_MODEL is not configured — AI mentor endpoints will return AI_NOT_CONFIGURED.")
    ok, msg = sandbox.docker_status()
    log.info("Sandbox: %s", msg if ok else f"UNAVAILABLE — {msg}")
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Backend for CodeMentor AI — progressive hints, evidence-based debugging and personalized learning.",
    lifespan=lifespan,
    docs_url="/docs",
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.middleware("http")
async def _limit_body_size(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > settings.MAX_REQUEST_BYTES:
        return JSONResponse(
            status_code=413,
            content={"error": {"code": "PAYLOAD_TOO_LARGE",
                               "message": f"Request body exceeds {settings.MAX_REQUEST_BYTES} bytes.",
                               "details": None}},
        )
    return await call_next(request)


register_error_handlers(app)

api = APIRouter(prefix=settings.API_V1_PREFIX)


@api.get("/health", tags=["health"])
def health():
    docker_ok, docker_msg = sandbox.docker_status()
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.APP_VERSION,
            "environment": settings.ENVIRONMENT, "ai_configured": settings.ai_configured,
            "ai_model": settings.OLLAMA_MODEL, "sandbox_available": docker_ok, "sandbox": docker_msg}


for module in (auth, profile, problems, execution, submissions, learning, mentor, snippets):
    api.include_router(module.router)
app.include_router(api)
