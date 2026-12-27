import logging
import time

import redis

from app.config import settings

log = logging.getLogger("ratelimit")

_client = redis.Redis.from_url(
    settings.redis_url,
    socket_connect_timeout=0.5,
    socket_timeout=0.5,
)


def check(scope: str, ident: str, limit: int, window: int = 60) -> tuple[bool, int, int]:
    """Fixed-window counter. Returns (allowed, remaining, retry_after_seconds).

    Fails open: if Redis is unreachable the request is allowed, because dropping
    monitoring data is worse than briefly losing rate limiting.
    """
    now = int(time.time())
    key = f"rl:{scope}:{ident}:{now // window}"
    try:
        pipe = _client.pipeline()
        pipe.incr(key)
        pipe.expire(key, window + 1)
        count = pipe.execute()[0]
    except redis.RedisError as e:
        log.warning("rate limiter unavailable, allowing request", extra={"error": str(e)})
        return True, limit, 0
    return count <= limit, max(0, limit - count), window - (now % window)
