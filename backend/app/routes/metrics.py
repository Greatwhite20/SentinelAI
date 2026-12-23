import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.metric import Metric
from app.schemas.metric import MetricCreate, MetricOut
from app.services.kafka_producer import publish_metric

router = APIRouter(prefix="/api/v1", tags=["metrics"])


@router.post("/metrics", status_code=202)
def submit_metrics(payload: MetricCreate):
    event = payload.model_dump(mode="json")
    event["event_id"] = str(uuid.uuid4())
    try:
        publish_metric(event)
    except BufferError:
        raise HTTPException(status_code=503, detail="Ingestion queue is full, retry shortly")
    return {"status": "accepted", "event_id": event["event_id"]}


@router.get("/metrics/latest", response_model=list[MetricOut])
def latest_per_service(db: Session = Depends(get_db)):
    q = (
        select(Metric)
        .distinct(Metric.service_name)
        .order_by(Metric.service_name, Metric.timestamp.desc())
    )
    return db.scalars(q).all()


@router.get("/metrics", response_model=list[MetricOut])
def query_metrics(
    service_name: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = Query(500, ge=1, le=5000),
    db: Session = Depends(get_db),
):
    q = select(Metric)
    if service_name:
        q = q.where(Metric.service_name == service_name)
    if start:
        q = q.where(Metric.timestamp >= start)
    if end:
        q = q.where(Metric.timestamp <= end)
    q = q.order_by(Metric.timestamp.desc()).limit(limit)
    return db.scalars(q).all()
