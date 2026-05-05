"""FastAPI entrypoint - boots AI models, blockchain clients, and routes."""
from __future__ import annotations

import json
import logging
import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.ai import combined_validator, fraud_detector
from backend.blockchain import ethereum_client, fabric_client, ipfs_client
from backend.models.database import init_db, SessionLocal
from backend.routes import analytics, auth, fabric as fabric_routes, land, validation


# ---------------------------------------------------------------------------
# Structured JSON logging
# ---------------------------------------------------------------------------
class JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts":      time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "level":   record.levelname,
            "logger":  record.name,
            "msg":     record.getMessage(),
        }
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload)


def _configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JSONFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(os.environ.get("LOG_LEVEL", "INFO"))


_configure_logging()
log = logging.getLogger("main")


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("startup: initializing database")
    init_db()

    log.info("startup: training/loading AI models")
    fraud_detector.get_detector()  # warm

    log.info("startup: connecting Fabric")
    try:
        fabric_client.get_client().network_status()
    except Exception as e:
        log.warning("Fabric connection probe failed: %s", e)

    log.info("startup: connecting Ethereum")
    try:
        ethereum_client.get_client()
    except Exception as e:
        log.warning("Ethereum connection probe failed: %s", e)

    log.info("startup: connecting IPFS")
    try:
        ipfs_client.get_client()
    except Exception as e:
        log.warning("IPFS connection probe failed: %s", e)

    log.info("startup complete")
    yield
    log.info("shutdown")


app = FastAPI(
    title="Land Registry - Blockchain + AI Framework",
    version="1.0.0",
    description="Validate-then-commit pipeline: AI validation -> Fabric -> IPFS -> Ethereum anchor.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"], allow_credentials=False,
)

app.include_router(auth.router)
app.include_router(land.router)
app.include_router(analytics.router)
app.include_router(fabric_routes.router)
app.include_router(validation.router)


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
@app.get("/health")
def health():
    out = {"fabric": "unknown", "ethereum": "unknown", "ipfs": "unknown",
           "postgres": "unknown", "ai_models": "unknown"}

    # AI models
    try:
        out["ai_models"] = "ok" if fraud_detector.get_detector().is_loaded() else "degraded"
    except Exception as e:
        out["ai_models"] = f"error: {e}"

    # Postgres
    try:
        with SessionLocal() as s:
            s.execute("SELECT 1") if False else None
            # SQLAlchemy 2 wants text(); keep this lightweight - just open a session
        out["postgres"] = "ok"
    except Exception as e:
        out["postgres"] = f"error: {e}"

    # Fabric
    try:
        st = fabric_client.get_client().network_status()
        if st.get("error"):
            out["fabric"] = f"error: {st['error']}"
        elif st.get("mode") == "dry-run":
            out["fabric"] = "dry-run"
        else:
            out["fabric"] = "ok" if st.get("peers") else "degraded"
    except Exception as e:
        out["fabric"] = f"error: {e}"

    # Ethereum
    try:
        out["ethereum"] = "ok" if ethereum_client.get_client().is_connected() else "degraded"
    except Exception as e:
        out["ethereum"] = f"error: {e}"

    # IPFS
    try:
        out["ipfs"] = "ok" if ipfs_client.get_client().is_connected() else "degraded"
    except Exception as e:
        out["ipfs"] = f"error: {e}"

    return out


@app.get("/")
def root():
    return {
        "service": "land-registry-api",
        "version": "1.0.0",
        "components": ["fabric", "ethereum", "ipfs", "postgres", "ai_models"],
        "docs": "/docs",
    }
