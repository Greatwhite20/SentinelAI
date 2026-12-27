
## Phase 3: security and reliability decisions

- **Fixed-window rate limit in Redis.** Simple and cheap, but it allows a burst of up to 2x the limit across a window boundary. A sliding window or token bucket would fix that if it ever matters.
- **The limiter fails open.** If Redis is down, ingestion continues, because losing telemetry is worse than losing throttling.
- **Reads are unauthenticated for now, and only rate limited per IP.** User login and role-based access are on the roadmap and are not claimed as done.
- **Failed authentication attempts are not rate limited,** so key guessing is not throttled. This is a known gap.
- **Liveness and readiness are separate.** Liveness never touches dependencies, so a database outage does not get the process killed and restarted pointlessly. Readiness checks Postgres, Kafka, and Redis. A Redis outage reports "degraded" (still serving traffic), while Postgres or Kafka down reports 503.
