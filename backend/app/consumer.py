import json
import logging
import signal
import time

from confluent_kafka import Consumer, KafkaError, TopicPartition
from sqlalchemy.dialects.postgresql import insert

from app.config import settings
from app.database import SessionLocal
from app.models.metric import Metric
from app.schemas.metric import MetricCreate

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("consumer")

running = True


def _stop(*_):
    global running
    running = False


signal.signal(signal.SIGINT, _stop)
signal.signal(signal.SIGTERM, _stop)


def save(event: dict) -> None:
    event_id = event.pop("event_id")
    data = MetricCreate.model_validate(event)  # raises if the event is malformed
    stmt = (
        insert(Metric)
        .values(event_id=event_id, **data.model_dump())
        .on_conflict_do_nothing(index_elements=["event_id"])  # duplicate-safe
    )
    with SessionLocal() as db:
        db.execute(stmt)
        db.commit()


def main() -> None:
    consumer = Consumer({
        "bootstrap.servers": settings.kafka_bootstrap,
        "group.id": "metrics-writers",
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,  # we commit only after the DB write succeeds
    })
    consumer.subscribe([settings.kafka_topic])
    log.info("consumer started, waiting for messages")

    try:
        while running:
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() != KafkaError._PARTITION_EOF:
                    log.error("kafka error: %s", msg.error())
                continue

            try:
                save(json.loads(msg.value()))
            except (ValueError, TypeError) as e:
                # malformed message: skip it for now (dead-letter topic comes next)
                log.error("bad message at offset %s: %s", msg.offset(), e)
            except Exception as e:
                # database problem: do NOT commit; rewind and retry the same message
                log.error("db write failed, retrying in 2s: %s", e)
                consumer.seek(TopicPartition(msg.topic(), msg.partition(), msg.offset()))
                time.sleep(2)
                continue

            consumer.commit(message=msg, asynchronous=False)
            log.info("saved partition=%s offset=%s", msg.partition(), msg.offset())
    finally:
        consumer.close()
        log.info("consumer stopped")


if __name__ == "__main__":
    main()
