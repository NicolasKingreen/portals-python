"""Client-side request pacing for the Portals API."""

from __future__ import annotations

import asyncio
import math
import threading
import time
from collections.abc import Callable, Mapping
from typing import Protocol

# Requests are spaced by 5% more than the advertised allowance, so that clock jitter and network
# latency cannot push a request over the limit.
_HEADROOM = 1.05

_LIMIT_HEADER = "x-ratelimit-limit"


class Pacer(Protocol):
    """Interface the transports use to pace outgoing requests."""

    def wait_sync(self) -> None: ...

    async def wait_async(self) -> None: ...

    def observe(self, headers: Mapping[str, str]) -> None: ...

    def cooldown(self, seconds: float) -> None: ...


class RateLimiter:
    """Spaces outgoing requests so the client stays inside the server's allowance.

    The Portals API advertises the caller's allowance in the `X-RateLimit-Limit` response
    header, so by default the limiter starts unthrottled and adopts the advertised limit after
    the first response. One client therefore works on the free tier (1 request per second), the
    50 GRAM tier (5 rps) and the 100 GRAM tier (20 rps) without any configuration.

    Args:
        requests_per_second: Fixed request rate. `None` (default) learns the rate from the
            `X-RateLimit-Limit` header; `math.inf` disables pacing entirely.
        clock: Monotonic clock used for scheduling. Intended for tests.

    Attributes:
        requests_per_second: The rate currently in effect, or `None` while the rate is still
            unknown in automatic mode.
        interval: Minimum number of seconds between two requests.
    """

    def __init__(
        self,
        requests_per_second: float | None = None,
        *,
        clock: Callable[[], float] | None = None,
    ) -> None:
        if requests_per_second is not None and (
            requests_per_second <= 0 or math.isnan(requests_per_second)
        ):
            raise ValueError("requests_per_second must be a positive number")
        self._explicit = requests_per_second is not None
        self._rate = requests_per_second
        self._clock = clock or time.monotonic
        self._lock = threading.Lock()
        self._last_sent_at: float | None = None
        self._cooldown_until: float | None = None

    def __repr__(self) -> str:
        mode = "explicit" if self._explicit else "automatic"
        return f"RateLimiter(requests_per_second={self._rate!r}, mode={mode})"

    @property
    def requests_per_second(self) -> float | None:
        """The rate currently in effect, or `None` while it is still unknown."""
        return self._rate

    @property
    def interval(self) -> float:
        """Minimum number of seconds between two requests."""
        return self._interval()

    def _interval(self) -> float:
        if self._rate is None or math.isinf(self._rate):
            return 0.0
        return _HEADROOM / self._rate

    def observe(self, headers: Mapping[str, str]) -> None:
        """Adopt the rate advertised by the server.

        Only has an effect in automatic mode; an explicitly configured rate is never overridden.
        """
        if self._explicit:
            return
        normalized = {key.lower(): value for key, value in headers.items()}
        raw = normalized.get(_LIMIT_HEADER)
        if raw is None:
            return
        try:
            limit = float(raw)
        except ValueError:
            return
        if limit <= 0 or math.isnan(limit):
            return
        with self._lock:
            self._rate = limit

    def cooldown(self, seconds: float) -> None:
        """Block further requests for `seconds`, used after the server throttled us."""
        if seconds <= 0:
            return
        with self._lock:
            until = self._clock() + seconds
            if self._cooldown_until is None or until > self._cooldown_until:
                self._cooldown_until = until

    def reserve(self) -> float:
        """Reserve the next slot and return the number of seconds the caller must wait."""
        with self._lock:
            now = self._clock()
            earliest = now
            if self._last_sent_at is not None:
                earliest = max(earliest, self._last_sent_at + self._interval())
            if self._cooldown_until is not None:
                earliest = max(earliest, self._cooldown_until)
            self._last_sent_at = earliest
            return max(0.0, earliest - now)

    def wait_sync(self) -> None:
        """Block until the next request may be sent."""
        delay = self.reserve()
        if delay > 0:
            time.sleep(delay)

    async def wait_async(self) -> None:
        """Block until the next request may be sent."""
        delay = self.reserve()
        if delay > 0:
            await asyncio.sleep(delay)
