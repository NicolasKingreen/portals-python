from __future__ import annotations

import math

import pytest

from portals import PortalsClient, RateLimiter


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def monotonic(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_automatic_mode_starts_unthrottled() -> None:
    limiter = RateLimiter()
    assert limiter.requests_per_second is None
    assert limiter.interval == 0.0


def test_automatic_mode_learns_rate_from_headers() -> None:
    limiter = RateLimiter()
    limiter.observe({"X-RateLimit-Limit": "20"})
    assert limiter.requests_per_second == 20.0
    assert limiter.interval == pytest.approx(1.05 / 20)


def test_header_lookup_is_case_insensitive() -> None:
    limiter = RateLimiter()
    limiter.observe({"x-ratelimit-limit": "5"})
    assert limiter.requests_per_second == 5.0


@pytest.mark.parametrize("value", ["abc", "0", "-3", ""])
def test_invalid_headers_are_ignored(value: str) -> None:
    limiter = RateLimiter()
    limiter.observe({"X-RateLimit-Limit": value})
    assert limiter.requests_per_second is None


def test_explicit_rate_is_never_overridden() -> None:
    limiter = RateLimiter(5)
    limiter.observe({"X-RateLimit-Limit": "20"})
    assert limiter.requests_per_second == 5.0


def test_infinite_rate_disables_pacing() -> None:
    limiter = RateLimiter(math.inf)
    assert limiter.interval == 0.0


@pytest.mark.parametrize("value", [0, -1.0, math.nan])
def test_invalid_rate_is_rejected(value: float) -> None:
    with pytest.raises(ValueError):
        RateLimiter(value)


def test_requests_are_evenly_spaced() -> None:
    clock = FakeClock()
    limiter = RateLimiter(5, clock=clock.monotonic)

    assert limiter.reserve() == 0.0
    assert limiter.reserve() == pytest.approx(1.05 / 5)

    clock.advance(10.0)
    assert limiter.reserve() == 0.0


def test_rate_learned_after_first_request_applies_to_the_next_one() -> None:
    clock = FakeClock()
    limiter = RateLimiter(clock=clock.monotonic)

    assert limiter.reserve() == 0.0
    limiter.observe({"X-RateLimit-Limit": "1"})

    assert limiter.reserve() == pytest.approx(1.05)


def test_cooldown_blocks_the_next_request() -> None:
    clock = FakeClock()
    limiter = RateLimiter(20, clock=clock.monotonic)

    limiter.reserve()
    limiter.cooldown(2.5)
    assert limiter.reserve() == pytest.approx(2.5)

    clock.advance(3.0)
    assert limiter.reserve() == 0.0


def test_concurrent_reservations_do_not_overlap() -> None:
    clock = FakeClock()
    limiter = RateLimiter(10, clock=clock.monotonic)

    first = limiter.reserve()
    second = limiter.reserve()
    third = limiter.reserve()

    assert first == 0.0
    assert second == pytest.approx(0.105)
    assert third == pytest.approx(0.21)


def test_client_exposes_its_limiter() -> None:
    with PortalsClient("key") as client:
        assert client.rate_limiter.requests_per_second is None

    with PortalsClient("key", requests_per_second=5) as client:
        assert client.rate_limiter.requests_per_second == 5

    limiter = RateLimiter(20)
    with PortalsClient("key", rate_limiter=limiter) as client:
        assert client.rate_limiter is limiter


def test_client_rejects_conflicting_limiter_configuration() -> None:
    with pytest.raises(ValueError, match="not both"):
        PortalsClient("key", requests_per_second=5, rate_limiter=RateLimiter(20))
