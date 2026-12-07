"""Small in-process sliding-window rate limiter.

Good enough for a single API process (development / pilot). With several workers, put
rate limiting in the reverse proxy or a shared store instead; see docs/deployment.md.
"""
import threading
import time
from collections import defaultdict, deque

from app.core.errors import AppError

_lock = threading.Lock()
_hits: dict[str, deque] = defaultdict(deque)


def check_rate(key: str, limit: int, window_seconds: int) -> None:
    now = time.monotonic()
    with _lock:
        q = _hits[key]
        while q and now - q[0] > window_seconds:
            q.popleft()
        if len(q) >= limit:
            raise AppError(429, "RATE_LIMITED", "Too many attempts. Please wait a minute and try again.")
        q.append(now)


def reset_rate_limits() -> None:
    with _lock:
        _hits.clear()
