import math
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.metric import Metric
from app.schemas.metric import MetricCreate, MetricOut
from app.services import cache
from app.services.kafka_producer import publish_metric
from app.security import ingest_guard, read_guard

router = APIRouter(prefix="/api/v1", tags=["metrics"])

LATEST_WINDOW_MINUTES = 60  # services silent for longer than this drop off the cards
LATEST_TTL = 3              # seconds
SERIES_TTL = 5              # seconds
RAW_MAX_MINUTES = 15        # up to this range, return raw points
TARGET_POINTS = 300         # above it, aggregate to roughly this many points

SERIES_SQL = text("""
    SELECT date_bin(CAST(:bucket AS interval), "timestamp", TIMESTAMPTZ '2000-01-01') AS bucket_ts,
           avg(cpu_usage) AS cpu_usage,
           avg(memory_usage) AS memory_usage,
           avg(response_time) AS response_time,
           coalesce(avg(error_rate), 0) AS error_rate,
           count(*) AS samples
    FROM metrics
    WHERE service_name = :svc AND "timestamp" >= :since
    GROUP BY bucket_ts
    ORDER BY bucket_ts
""")


@router.post("/metrics", status_code=202, dependencies=[Depends(ingest_guard)])
def submit_metrics(payload: MetricCreate):
    event = payload.model_dump(mode="json")
    event["event_id"] = str(uuid.uuid4())
    try:
        publish_metric(event)
    except BufferError:
        raise HTTPException(status_code=503, detail="Ingestion queue is full, retry shortly")
    return {"status": "accepted", "event_id": event["event_id"]}


@router.get("/metrics/latest", response_model=list[MetricOut], dependencies=[Depends(read_guard)])
def latest_per_service(db: Session = Depends(get_db)):
    cached = cache.get_json("latest")
    if cached is not None:
        return cached

    since = datetime.now(timezone.utc) - timedelta(minutes=LATEST_WINDOW_MINUTES)
    q = (
        select(Metric)
        .where(Metric.timestamp >= since)
        .distinct(Metric.service_name)
        .order_by(Metric.service_name, Metric.timestamp.desc())
    )
    rows = db.scalars(q).all()
    data = [MetricOut.model_validate(r).model_dump(mode="json") for r in rows]
    cache.set_json("latest", data, LATEST_TTL)
    return data


@router.get("/metrics/series", dependencies=[Depends(read_guard)])
def metric_series(
    service_name: str = Query(..., min_length=1, max_length=100),
    minutes: int = Query(15, ge=1, le=10080),
    db: Session = Depends(get_db),
):
    key = f"series:{service_name}:{minutes}"
    cached = cache.get_json(key)
    if cached is not None:
        return cached

    since = datetime.now(timezone.utc) - timedelta(minutes=minutes)
    if minutes <= RAW_MAX_MINUTES:
        rows = db.scalars(
            select(Metric)
            .where(Metric.service_name == service_name, Metric.timestamp >= since)
            .order_by(Metric.timestamp.asc())
            .limit(5000)
        ).all()
        data = [MetricOut.model_validate(r).model_dump(mode="json") for r in rows]
    else:
        bucket = max(5, math.ceil(minutes * 60 / TARGET_POINTS))
        rows = db.execute(
            SERIES_SQL,
            {"bucket": f"{bucket} seconds", "svc": service_name, "since": since},
        ).mappings().all()
        data = [
            {
                "timestamp": r["bucket_ts"].isoformat(),
                "cpu_usage": float(r["cpu_usage"]),
                "memory_usage": float(r["memory_usage"]),
                "response_time": float(r["response_time"]),
                "error_rate": float(r["error_rate"]),
                "samples": r["samples"],
            }
            for r in rows
        ]

    cache.set_json(key, data, SERIES_TTL)
    return data


@router.get("/metrics", response_model=list[MetricOut], dependencies=[Depends(read_guard)])
def query_metrics(
    service_name: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = Query(500, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    q = select(Metric)
    if service_name:
        q = q.where(Metric.service_name == service_name)
    if start:
        q = q.where(Metric.timestamp >= start)
    if end:
        q = q.where(Metric.timestamp <= end)
    q = q.order_by(Metric.timestamp.desc()).limit(limit).offset(offset)
    return db.scalars(q).all()


@router.get("/cache/stats", dependencies=[Depends(read_guard)])
def cache_stats():
    return cache.stats()
