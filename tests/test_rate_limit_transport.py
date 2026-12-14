from __future__ import annotations

from collections.abc import Mapping

import httpx2
import pytest

from portals import PortalsClient, RateLimitError
from portals._transport import AsyncTransport, SyncTransport


class FakePacer:
    def __init__(self) -> None:
        self.waits = 0
        self.observed: list[dict[str, str]] = []
        self.cooldowns: list[float] = []

    def wait_sync(self) -> None:
        self.waits += 1

    async def wait_async(self) -> None:
        self.waits += 1

    def observe(self, headers: Mapping[str, str]) -> None:
        self.observed.append({key.lower(): value for key, value in headers.items()})

    def cooldown(self, seconds: float) -> None:
        self.cooldowns.append(seconds)


def _rate_limited(request: httpx2.Request) -> httpx2.Response:
    return httpx2.Response(
        429,
        json={"code": "RATE_LIMITED", "message": "too many requests"},
        headers={
            "X-RateLimit-Limit": "1",
            "X-RateLimit-Remaining": "0",
            "X-RateLimit-Reset": "1",
        },
        request=request,
    )


def _ok(request: httpx2.Request) -> httpx2.Response:
    return httpx2.Response(
        200,
        json={"balance": "1.0", "frozen_funds": "0.0", "premarket_funds": "0.0"},
        headers={
            "X-RateLimit-Limit": "5",
            "X-RateLimit-Remaining": "4",
            "X-RateLimit-Reset": "1",
        },
        request=request,
    )


def test_transport_paces_and_observes_every_request() -> None:
    pacer = FakePacer()
    http = httpx2.Client(transport=httpx2.MockTransport(_ok))
    transport = SyncTransport(
        "key",
        base_url="https://example.test",
        timeout=5.0,
        client=http,
        rate_limiter=pacer,
    )
    transport.request("GET", "/partners/users/wallets/")
    http.close()

    assert pacer.waits == 1
    assert pacer.observed[0]["x-ratelimit-limit"] == "5"


def test_throttled_read_is_retried() -> None:
    calls: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(request)
        return _rate_limited(request) if len(calls) == 1 else _ok(request)

    pacer = FakePacer()
    http = httpx2.Client(transport=httpx2.MockTransport(handler))
    transport = SyncTransport(
        "key",
        base_url="https://example.test",
        timeout=5.0,
        client=http,
        rate_limiter=pacer,
        max_retries=2,
    )
    transport.request("GET", "/partners/users/wallets/")
    http.close()

    assert len(calls) == 2
    assert pacer.waits == 2
    assert pacer.cooldowns == [1.0]


def test_throttled_read_uses_retry_after_without_rate_limit_headers() -> None:
    calls: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(request)
        if len(calls) == 1:
            return httpx2.Response(
                429,
                json={"code": "RATE_LIMITED", "message": "slow down", "retry_after": 3},
                request=request,
            )
        return _ok(request)

    pacer = FakePacer()
    http = httpx2.Client(transport=httpx2.MockTransport(handler))
    transport = SyncTransport(
        "key",
        base_url="https://example.test",
        timeout=5.0,
        client=http,
        rate_limiter=pacer,
        max_retries=1,
    )
    transport.request("GET", "/partners/users/wallets/")
    http.close()

    assert len(calls) == 2
    assert pacer.cooldowns == [3.0]


def test_throttled_write_is_not_retried() -> None:
    calls: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(request)
        return _rate_limited(request)

    pacer = FakePacer()
    http = httpx2.Client(transport=httpx2.MockTransport(handler))
    transport = SyncTransport(
        "key",
        base_url="https://example.test",
        timeout=5.0,
        client=http,
        rate_limiter=pacer,
        max_retries=2,
    )
    with pytest.raises(RateLimitError):
        transport.request("POST", "/partners/nfts")
    http.close()

    assert len(calls) == 1
    assert pacer.waits == 1
    assert pacer.cooldowns == []


def test_retries_are_bounded() -> None:
    calls: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(request)
        return _rate_limited(request)

    pacer = FakePacer()
    http = httpx2.Client(transport=httpx2.MockTransport(handler))
    transport = SyncTransport(
        "key",
        base_url="https://example.test",
        timeout=5.0,
        client=http,
        rate_limiter=pacer,
        max_retries=2,
    )
    with pytest.raises(RateLimitError):
        transport.request("GET", "/partners/users/wallets/")
    http.close()

    assert len(calls) == 3
    assert pacer.waits == 3
    assert pacer.cooldowns == [1.0, 1.0]


def test_client_learns_the_rate_from_responses() -> None:
    http = httpx2.Client(transport=httpx2.MockTransport(_ok))
    with PortalsClient("key", client=http) as client:
        client.wallet.get()
        assert client.rate_limiter.requests_per_second == 5.0
    http.close()


async def test_async_transport_retries_throttled_reads() -> None:
    calls: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(request)
        return _rate_limited(request) if len(calls) == 1 else _ok(request)

    pacer = FakePacer()
    http = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    transport = AsyncTransport(
        "key",
        base_url="https://example.test",
        timeout=5.0,
        client=http,
        rate_limiter=pacer,
        max_retries=1,
    )
    await transport.request("GET", "/partners/users/wallets/")
    await http.aclose()

    assert len(calls) == 2
    assert pacer.waits == 2
    assert pacer.cooldowns == [1.0]
