"""CodeMentor AI — FastAPI application entry point."""
import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import auth, execution, learning, mentor, problems, profile, snippets, submissions
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.errors import register_error_handlers
from app.seed.problems import seed_problems
from app.services import sandbox

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("codementor")


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        added = seed_problems(db)
        if added:
            log.info("Seeded %d practice problems", added)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    if not settings.ai_configured:
        log.warning("GROQ_API_KEY is not set — AI mentor endpoints will return AI_NOT_CONFIGURED.")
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
    allow_methods=["*"],
    allow_headers=["*"],
)
register_error_handlers(app)

api = APIRouter(prefix=settings.API_V1_PREFIX)


@api.get("/health", tags=["health"])
def health():
    docker_ok, docker_msg = sandbox.docker_status()
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.APP_VERSION,
            "environment": settings.ENVIRONMENT, "ai_configured": settings.ai_configured,
            "ai_model": settings.GROQ_MODEL, "sandbox_available": docker_ok, "sandbox": docker_msg}


for module in (auth, profile, problems, execution, submissions, learning, mentor, snippets):
    api.include_router(module.router)
app.include_router(api)
