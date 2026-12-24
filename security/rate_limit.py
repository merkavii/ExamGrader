# * ==============================================================================
# *                    In-Memory Sliding-Window Rate Limiter
# * ==============================================================================

from collections import defaultdict, deque
import threading
import time


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window rate limiter for auth endpoints."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check_and_record(
        self, key: str, max_attempts: int, window_seconds: int
    ) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - max(1, window_seconds)
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= max_attempts:
                retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
                return False, retry_after
            bucket.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


auth_rate_limiter = SlidingWindowRateLimiter()
