"""Tiny in-process sliding-window rate limiter.

Good enough for a single-process deployment (the default uvicorn worker count)
and for tests. If you scale to several workers or hosts, swap this for a Redis
backed limiter — the call sites only need ``check``/``hit``.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        bucket = self._hits[key]
        cutoff = now - self.window
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        return bucket

    def retry_after(self, key: str) -> int:
        with self._lock:
            now = time.monotonic()
            bucket = self._prune(key, now)
            if len(bucket) < self.limit:
                return 0
            return max(1, int(self.window - (now - bucket[0])) + 1)

    def hit(self, key: str) -> int:
        """Record a hit and return 0, or the seconds to wait if over the limit."""
        with self._lock:
            now = time.monotonic()
            bucket = self._prune(key, now)
            if len(bucket) >= self.limit:
                return max(1, int(self.window - (now - bucket[0])) + 1)
            bucket.append(now)
            return 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


def client_key(request: Request, bucket: str) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = forwarded.split(",")[0].strip() if forwarded else ""
    if not ip and request.client:
        ip = request.client.host
    return f"{bucket}:{ip or 'unknown'}"


def enforce(limiter: SlidingWindowLimiter, request: Request, bucket: str) -> None:
    wait = limiter.hit(client_key(request, bucket))
    if wait:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many requests. Try again in {wait}s.",
            headers={"Retry-After": str(wait)},
        )
