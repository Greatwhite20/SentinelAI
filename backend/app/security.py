import hashlib
import hmac

from fastapi import Depends, Header, HTTPException, Request, Response

from app.config import settings
from app.services import ratelimit


def _enforce(response: Response, scope: str, ident: str, limit: int) -> None:
    allowed, remaining, retry_after = ratelimit.check(scope, ident, limit)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={
                "Retry-After": str(retry_after),
                "X-RateLimit-Limit": str(limit),
                "X-RateLimit-Remaining": "0",
            },
        )
    response.headers["X-RateLimit-Limit"] = str(limit)
    response.headers["X-RateLimit-Remaining"] = str(remaining)


def require_api_key(x_api_key: str | None = Header(default=None)) -> str:
    if not x_api_key:
        raise HTTPException(401, "Missing X-API-Key header", headers={"WWW-Authenticate": "ApiKey"})
    supplied = x_api_key.encode()
    ok = False
    for key in settings.api_key_list:  # check every key so timing doesn't reveal which matched
        ok |= hmac.compare_digest(supplied, key.encode())
    if not ok:
        raise HTTPException(401, "Invalid API key", headers={"WWW-Authenticate": "ApiKey"})
    return x_api_key


def ingest_guard(response: Response, api_key: str = Depends(require_api_key)) -> None:
    ident = hashlib.sha256(api_key.encode()).hexdigest()[:12]  # never store the raw key
    _enforce(response, "ingest", ident, settings.ingest_rate_limit)


def read_guard(request: Request, response: Response) -> None:
    ident = request.client.host if request.client else "unknown"
    _enforce(response, "read", ident, settings.read_rate_limit)
