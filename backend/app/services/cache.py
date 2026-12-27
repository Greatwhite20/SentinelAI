import json
import logging

import redis

from app.config import settings

log = logging.getLogger("cache")

_client = redis.Redis.from_url(
    settings.redis_url,
    decode_responses=True,
    socket_connect_timeout=0.5,
    socket_timeout=0.5,
)


def get_json(key: str):
    """Return the cached value, or None on a miss OR if Redis is unavailable."""
    try:
        raw = _client.get(key)
        _client.incr("stats:hits" if raw is not None else "stats:misses")
    except redis.RedisError as e:
        log.warning("cache unavailable, falling back to database: %s", e)
        return None
    return json.loads(raw) if raw is not None else None


def set_json(key: str, value, ttl: int) -> None:
    try:
        _client.setex(key, ttl, json.dumps(value))
    except redis.RedisError as e:
        log.warning("cache write failed: %s", e)


def stats() -> dict:
    try:
        hits = int(_client.get("stats:hits") or 0)
        misses = int(_client.get("stats:misses") or 0)
    except redis.RedisError:
        return {"redis": "down"}
    total = hits + misses
    return {
        "redis": "up",
        "hits": hits,
        "misses": misses,
        "hit_rate": round(hits / total, 3) if total else None,
    }


def ping() -> bool:
    try:
        return bool(_client.ping())
    except redis.RedisError:
        return False
