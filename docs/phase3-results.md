
## Phase 3b: security and reliability tests

Date:27/12/26. Conditions: 3 sample agents sharing one API key, ingest limit 120 requests/min per key.

### Authentication
- No key: 401 
- Wrong key:401 
- Valid key:202 

### Rate limiting
- Burst of 150 rapid requests with a valid key: 108 responses with 422 (passed limiter), 42 responses with 429 (rate limited)
- Retry-After header present on 429: yes
- Agents backed off and resumed on their own: yes
- Note: the count is not exact, because the agents share the same key and a request can cross a minute boundary.

### Health checks (/health/ready)
- All services up:ok
- Redis stopped: status degraded, HTTP 202 
- Postgres stopped: status unavailable , HTTP 503 
- /health (liveness) during the Postgres outage: HTTP 200 

### Structured logging
- Request log lines are JSON with a request_id: yes
- API key appears in logs: no 
