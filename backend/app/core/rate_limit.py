"""Simple in-memory sliding-window rate limiter, keyed per user and bucket.

Good enough for a single-process MVP. For multiple workers, swap for Redis.
"""
import threading
import time
from collections import defaultdict, deque

from fastapi import Depends

from app.core.config import settings
from app.core.errors import AppError
from app.core.security import get_current_user
from app.models import User

_lock = threading.Lock()
_hits: dict[tuple[str, int], deque] = defaultdict(deque)


def _check(bucket: str, user_id: int, limit: int, window: float = 60.0) -> None:
    now = time.monotonic()
    with _lock:
        q = _hits[(bucket, user_id)]
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= limit:
            retry = int(window - (now - q[0])) + 1
            raise AppError(429, "RATE_LIMITED",
                           f"Too many requests. Please wait {retry}s and try again.",
                           headers={"Retry-After": str(retry)})
        q.append(now)


def reset_rate_limits() -> None:
    with _lock:
        _hits.clear()


def ai_rate_limit(user: User = Depends(get_current_user)) -> User:
    _check("ai", user.id, settings.RATE_LIMIT_AI_PER_MIN)
    return user


def exec_rate_limit(user: User = Depends(get_current_user)) -> User:
    _check("exec", user.id, settings.RATE_LIMIT_EXEC_PER_MIN)
    return user
