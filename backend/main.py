"""RunDeck Agent – FastAPI application entry point."""

import logging
import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings

# ─── Configure Timezone ───────────────────────────────────────────
os.environ["TZ"] = settings.timezone
if hasattr(time, "tzset"):
    time.tzset()

from db.database import init_db
from api.webhook import router as webhook_router
from api.executions import router as executions_router
from api.settings import router as settings_router
from api.ws import router as ws_router
from api.agent import router as agent_router
from scheduler.jobs import setup_scheduler

# ─── Logging ──────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


# ─── Lifespan ─────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    logger.info("Starting RunDeck Agent backend...")
    await init_db()
    setup_scheduler()
    logger.info("Backend ready.")
    yield
    logger.info("Shutting down...")
    from services.rundeck_client import rundeck_client
    await rundeck_client.close()


# ─── App ──────────────────────────────────────────────────────────

app = FastAPI(
    title="RunDeck Agent",
    description="RunDeck 任务监控与日志分析平台",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS
origins = [o.strip() for o in settings.cors_origins.split(",")]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
app.include_router(webhook_router)
app.include_router(executions_router)
app.include_router(settings_router)
app.include_router(ws_router)
app.include_router(agent_router)


@app.get("/")
async def root():
    return {"service": "RunDeck Agent", "version": "0.1.0", "status": "running"}


@app.get("/health")
async def health():
    return {"status": "ok"}
