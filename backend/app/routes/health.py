from fastapi import APIRouter, Response
from sqlalchemy import text

from app.database import engine
from app.services import cache
from app.services.kafka_producer import check_kafka

router = APIRouter(tags=["health"])


@router.get("/health")
def liveness():
    """Is the process alive? Touches no dependencies."""
    return {"status": "ok"}


@router.get("/health/ready")
def readiness(response: Response):
    """Can this instance serve traffic? Checks every dependency."""
    checks = {}
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        checks["postgres"] = "up"
    except Exception:
        checks["postgres"] = "down"
    try:
        check_kafka()
        checks["kafka"] = "up"
    except Exception:
        checks["kafka"] = "down"
    checks["redis"] = "up" if cache.ping() else "down"

    if checks["postgres"] == "down" or checks["kafka"] == "down":
        response.status_code = 503
        status = "unavailable"
    elif checks["redis"] == "down":
        status = "degraded"  # still serves traffic, just without the cache
    else:
        status = "ok"
    return {"status": status, "checks": checks}
