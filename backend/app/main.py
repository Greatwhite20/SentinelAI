import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import Base, engine
from app.logging_config import setup_logging
from app.models import metric  # noqa: F401  (registers the table)
from app.routes import health, metrics
from app.services.kafka_producer import flush

setup_logging(settings.log_level)
log = logging.getLogger("app.main")

Base.metadata.create_all(bind=engine)  # fine for now; migrations (Alembic) later


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not settings.api_key_list:
        log.warning("no ingest API keys configured; all ingestion requests will be rejected")
    yield
    flush()  # send any buffered messages on shutdown


app = FastAPI(title="SentinelAI", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_log(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("unhandled error", extra={"request_id": request_id, "path": request.url.path})
        raise
    response.headers["X-Request-ID"] = request_id
    log.info(
        "request",
        extra={
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,  # path only: no query string, no headers, so no secrets
            "status": response.status_code,
            "duration_ms": round((time.perf_counter() - start) * 1000, 1),
        },
    )
    return response


app.include_router(health.router)
app.include_router(metrics.router)
