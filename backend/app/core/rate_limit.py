"""Small in-process limiter for isolated demo abuse control."""

from collections import defaultdict, deque
from threading import Lock
from time import monotonic

from app.core.errors import ApiError


class FixedWindowRateLimiter:
    """Bound demo actions per process; production requires a shared external limiter."""

    def __init__(self, limit: int, window_seconds: float) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._events: defaultdict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str) -> None:
        now = monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            events = self._events[key]
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= self.limit:
                raise ApiError(429, "rate_limited", "Too many demo actions; try again shortly")
            events.append(now)
