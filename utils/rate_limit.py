"""One limit on Gemini chat requests, shared by triage and account briefs."""

from __future__ import annotations

import asyncio
import os
import threading
import time
from collections import deque

from langchain_core.rate_limiters import BaseRateLimiter


class SlidingWindowLimiter(BaseRateLimiter):
    """Allow a number of requests in any 60 seconds. Later requests wait for a free place."""

    def __init__(self, per_minute: int, window: float = 60) -> None:
        self.per_minute = per_minute
        self.window = window
        self._starts: deque[float] = deque()
        self._lock = threading.Lock()

    def _reserve(self) -> float:
        """Take a place and return 0, or return the seconds until one is free."""
        with self._lock:
            now = time.monotonic()
            while self._starts and now - self._starts[0] >= self.window:
                self._starts.popleft()
            if len(self._starts) < self.per_minute:
                self._starts.append(now)
                return 0
            return self.window - (now - self._starts[0])

    def acquire(self, *, blocking: bool = True) -> bool:
        while wait := self._reserve():
            if not blocking:
                return False
            time.sleep(wait)
        return True

    async def aacquire(self, *, blocking: bool = True) -> bool:
        while wait := self._reserve():
            if not blocking:
                return False
            await asyncio.sleep(wait)
        return True


# The free Gemini plan allows 15 chat requests a minute.
gemini_limiter = SlidingWindowLimiter(int(os.getenv("GEMINI_REQUESTS_PER_MINUTE") or 14))
