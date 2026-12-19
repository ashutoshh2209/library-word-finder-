"""Single-process in-memory sliding-window rate limiter (v1).

For multi-worker or horizontally scaled deployments, replace this with a
shared Redis-backed limiter or enforce rate limiting at the API gateway.
"""

from __future__ import annotations

import math
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by client identifier (IP)."""

    def __init__(
        self,
        max_requests: int,
        window_seconds: float = 60.0,
        time_func: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._time_func = time_func
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> tuple[bool, int]:
        """Check and record one request for ``key``.

        Returns:
            ``(allowed, retry_after_seconds)`` where ``retry_after_seconds`` is
            ``0`` when allowed and at least ``1`` when rate-limited.
        """
        if self.max_requests <= 0:
            return False, max(1, math.ceil(self.window_seconds))

        now = self._time_func()
        cutoff = now - self.window_seconds

        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self.max_requests:
                retry_after = math.ceil((bucket[0] + self.window_seconds) - now)
                return False, max(1, retry_after)

            bucket.append(now)
            return True, 0

    def reset(self) -> None:
        """Clear all recorded request timestamps (useful in tests)."""
        with self._lock:
            self._hits.clear()
