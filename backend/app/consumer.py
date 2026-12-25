import json
import logging
import signal
import time

from confluent_kafka import Consumer, KafkaError, Producer
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import InterfaceError, OperationalError

from app.config import settings
from app.database import SessionLocal
from app.models.metric import Metric
from app.schemas.metric import MetricCreate

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("consumer")

TRANSIENT = (OperationalError, InterfaceError)  # database unreachable
MAX_OTHER_ATTEMPTS = 3                          # other DB errors: give up after 3 tries
MAX_BACKOFF = 30

running = True


def _stop(*_):
    global running
    running = False


signal.signal(signal.SIGINT, _stop)
signal.signal(signal.SIGTERM, _stop)


class BadEvent(Exception):
    """A message that can never be processed successfully (poison message)."""


def parse(raw) -> tuple[str, MetricCreate]:
    try:
        event = json.loads(raw)
    except (ValueError, TypeError) as e:
        raise BadEvent(f"invalid JSON: {e}")
    if not isinstance(event, dict) or not event.get("event_id"):
        raise BadEvent("missing event_id")
    event_id = str(event.pop("event_id"))
    if len(event_id) > 36:
        raise BadEvent("event_id longer than 36 characters")
    try:
        return event_id, MetricCreate.model_validate(event)
    except ValueError as e:
        raise BadEvent(f"schema validation failed: {e}")


def write(event_id: str, data: MetricCreate) -> None:
    stmt = (
        insert(Metric)
        .values(event_id=event_id, **data.model_dump())
        .on_conflict_do_nothing(index_elements=["event_id"])  # duplicate-safe
    )
    with SessionLocal() as db:
        db.execute(stmt)
        db.commit()


def wait(seconds: float) -> None:
    """Sleep, but wake up early if shutdown was requested."""
    end = time.time() + seconds
    while running and time.time() < end:
        time.sleep(0.1)


def process(raw) -> None:
    event_id, data = parse(raw)  # raises BadEvent for poison messages
    attempt = 0
    other_failures = 0
    while True:
        attempt += 1
        try:
            write(event_id, data)
            return
        except TRANSIENT as e:
            if not running:
                raise
            delay = min(MAX_BACKOFF, 2 ** min(attempt, 5))
            log.warning("database unavailable (attempt %s), retrying in %ss: %s",
                        attempt, delay, str(e).splitlines()[0])
            wait(delay)
        except Exception as e:
            other_failures += 1
            if other_failures >= MAX_OTHER_ATTEMPTS:
                raise BadEvent(f"database rejected the event: {e}")
            wait(1)


dlq_producer = Producer({"bootstrap.servers": settings.kafka_bootstrap, "acks": "all"})


def send_to_dlq(msg, reason: str) -> None:
    reason = " ".join(reason.split())[:500]
    source = f"{msg.topic()}[{msg.partition()}]@{msg.offset()}"
    dlq_producer.produce(
        settings.kafka_dlq_topic,
        key=msg.key(),
        value=msg.value(),
        headers=[("error", reason.encode()), ("source", source.encode())],
    )
    if dlq_producer.flush(10) > 0:
        raise RuntimeError("could not deliver message to the DLQ")
    log.warning("sent to DLQ (%s): %s", source, reason)


def main() -> None:
    consumer = Consumer({
        "bootstrap.servers": settings.kafka_bootstrap,
        "group.id": "metrics-writers",
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,  # commit only after the DB write (or DLQ) succeeds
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
                process(msg.value())
                outcome = "saved"
            except BadEvent as e:
                try:
                    send_to_dlq(msg, str(e))
                except Exception as dlq_err:
                    log.error("DLQ failed, stopping without commit: %s", dlq_err)
                    break
                outcome = "dead-lettered"
            except Exception as e:
                # shutdown requested while retrying: leave the message uncommitted
                log.info("stopping without commit: %s", str(e).splitlines()[0])
                break

            consumer.commit(message=msg, asynchronous=False)
            log.info("%s partition=%s offset=%s", outcome, msg.partition(), msg.offset())
    finally:
        consumer.close()
        log.info("consumer stopped")


if __name__ == "__main__":
    main()
