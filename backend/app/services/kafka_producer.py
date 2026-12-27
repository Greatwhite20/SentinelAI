import json
import logging

from confluent_kafka import Producer

from app.config import settings

log = logging.getLogger("producer")

_producer = Producer({
    "bootstrap.servers": settings.kafka_bootstrap,
    "enable.idempotence": True,   # broker-side duplicate protection for producer retries
    "acks": "all",
    "linger.ms": 5,
    "message.timeout.ms": 10000,  # give up (and log) after 10s instead of 5 minutes
})


def _on_delivery(err, msg):
    if err is not None:
        log.error("delivery failed: %s", err)


def publish_metric(event: dict) -> None:
    _producer.produce(
        settings.kafka_topic,
        key=event["service_name"],  # same service -> same partition -> ordered
        value=json.dumps(event),
        on_delivery=_on_delivery,
    )
    _producer.poll(0)


def flush(timeout: float = 5) -> None:
    _producer.flush(timeout)


def check_kafka(timeout: float = 2.0) -> None:
    """Raises if the broker is unreachable (used by the readiness check)."""
    _producer.list_topics(topic=settings.kafka_topic, timeout=timeout)
