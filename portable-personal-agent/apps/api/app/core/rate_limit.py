"""Minimal in-memory rate limiter.

Single-process only — good enough for one API container in Phase 1.
Once Redis is introduced (Phase 7, for scheduled automations) this should
move to a Redis-backed limiter so it works across multiple API replicas.
"""

import time
from collections import defaultdict

from fastapi import HTTPException, Request, status

_attempts: dict[str, list[float]] = defaultdict(list)
WINDOW_SECONDS = 60
MAX_ATTEMPTS = 10


def rate_limit_login(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    now = time.time()
    attempts = _attempts[ip]
    attempts[:] = [t for t in attempts if now - t < WINDOW_SECONDS]
    if len(attempts) >= MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts, try again shortly",
        )
    attempts.append(now)
