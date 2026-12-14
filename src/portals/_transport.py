from __future__ import annotations

import asyncio
import threading
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from functools import cache
from typing import Any, TypeVar, overload

import httpx2
from pydantic import BaseModel, TypeAdapter, ValidationError

from ._models import RateLimit
from ._ratelimit import Pacer, RateLimiter
from ._version import __version__
from .exceptions import (
    AccessDeniedError,
    APIError,
    AuthenticationError,
    BetOutcomeUnknownError,
    InvalidResponseError,
    MarketFeedUnavailableError,
    RateLimitError,
    ResponseValidationError,
    TransportError,
)

# Methods that are safe to repeat after the server rejected them with HTTP 429.
IDEMPOTENT_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


@cache
def _adapter(model: Any) -> TypeAdapter[Any]:
    return TypeAdapter(model)


_T = TypeVar("_T")


def _describe_validation_error(exc: ValidationError, *, limit: int = 5) -> str:
    """Render the first few Pydantic errors as a single readable line."""
    errors = exc.errors()
    parts = []
    for error in errors[:limit]:
        location = ".".join(str(item) for item in error.get("loc", ())) or "<root>"
        parts.append(f"{location}: {error.get('msg', 'invalid value')}")
    if len(errors) > limit:
        parts.append(f"... and {len(errors) - limit} more")
    return "; ".join(parts)


def dump_model(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(mode="json", by_alias=True, exclude_none=True)


def prepare_params(params: Mapping[str, Any] | None) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in (params or {}).items():
        if value is None:
            continue
        if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
            value = ",".join(str(_param_value(item)) for item in value)
        else:
            value = _param_value(value)
        result[key] = value
    return result


def _param_value(value: Any) -> Any:
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


class BaseTransport:
    def __init__(
        self,
        api_key: str,
        *,
        base_url: str,
        timeout: float | httpx2.Timeout,
        rate_limiter: Pacer | None = None,
        max_retries: int = 2,
    ) -> None:
        if not api_key.strip():
            raise ValueError("api_key must not be empty")
        if max_retries < 0:
            raise ValueError("max_retries must not be negative")
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._headers = {
            "Authorization": f"partners {api_key}",
            "Accept": "application/json",
            "User-Agent": f"portals-api-python/{__version__}",
        }
        self._limiter = rate_limiter if rate_limiter is not None else RateLimiter()
        self._max_retries = max_retries
        self.last_rate_limit: RateLimit | None = None

    @property
    def rate_limiter(self) -> Pacer:
        """The pacer used to space outgoing requests."""
        return self._limiter

    def _attempts(self, method: str) -> int:
        """Number of attempts allowed for `method`, counting the first one."""
        if method.upper() in IDEMPOTENT_METHODS:
            return self._max_retries + 1
        return 1

    @staticmethod
    def _retry_delay(exc: RateLimitError) -> float:
        """Seconds to wait before repeating a request the server throttled."""
        rate_limit = exc.rate_limit
        if rate_limit is not None and rate_limit.reset_seconds > 0:
            return float(rate_limit.reset_seconds)
        if exc.retry_after is not None and exc.retry_after > 0:
            return float(exc.retry_after)
        return 1.0

    def _url(self, path: str) -> str:
        if not path.startswith("/"):
            raise ValueError("path must start with '/'")
        return f"{self._base_url}{path}"

    def _handle_response(self, response: httpx2.Response, response_model: Any) -> Any:
        self.last_rate_limit = RateLimit.from_headers(response.headers)
        if response.status_code >= 400:
            self._raise_api_error(response)
        if response.status_code == 204 or not response.content:
            return None
        try:
            data = response.json()
        except ValueError as exc:
            raise InvalidResponseError("The Portals API returned invalid JSON") from exc
        if response_model is None:
            return data
        try:
            return _adapter(response_model).validate_python(data)
        except ValidationError as exc:
            raise ResponseValidationError(
                f"The response from {response.request.method} {response.request.url.path} "
                f"does not match the expected model: {_describe_validation_error(exc)}",
                response=data,
                errors=exc.errors(),
            ) from exc

    def _raise_api_error(self, response: httpx2.Response) -> None:
        try:
            data = response.json() if response.content else None
        except ValueError:
            data = None
        retry_after: int | None = None
        if isinstance(data, dict):
            message = str(
                data.get("message")
                or f"Portals API request failed with HTTP {response.status_code}"
            )
            code = str(data["code"]) if data.get("code") is not None else None
            raw_retry_after = data.get("retry_after")
            if isinstance(raw_retry_after, int) and not isinstance(raw_retry_after, bool):
                retry_after = raw_retry_after
        else:
            message = response.text.strip() or (
                f"Portals API request failed with HTTP {response.status_code}"
            )
            code = None

        error_type: type[APIError] = APIError
        if response.status_code == 401:
            error_type = AuthenticationError
        elif response.status_code == 403:
            error_type = AccessDeniedError
        elif response.status_code == 429:
            error_type = RateLimitError
        elif response.status_code == 503 and code == "MARKET_FEED_UNAVAILABLE":
            error_type = MarketFeedUnavailableError
        elif response.status_code == 504 and code == "BET_OUTCOME_UNKNOWN":
            error_type = BetOutcomeUnknownError
        raise error_type(
            message,
            status_code=response.status_code,
            code=code,
            response=data,
            rate_limit=self.last_rate_limit,
            retry_after=retry_after,
        )


class SyncTransport(BaseTransport):
    def __init__(
        self,
        api_key: str,
        *,
        base_url: str,
        timeout: float | httpx2.Timeout,
        client: httpx2.Client | None = None,
        rate_limiter: Pacer | None = None,
        max_retries: int = 2,
    ) -> None:
        super().__init__(
            api_key,
            base_url=base_url,
            timeout=timeout,
            rate_limiter=rate_limiter,
            max_retries=max_retries,
        )
        self._client = client
        self._owns_client = client is None
        self._lock = threading.Lock()

    def _get_client(self) -> httpx2.Client:
        if self._client is None:
            with self._lock:
                if self._client is None:
                    self._client = httpx2.Client(timeout=self._timeout)
        return self._client

    @overload
    def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json_data: Any = None,
        response_model: None = None,
    ) -> Any: ...

    @overload
    def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json_data: Any = None,
        response_model: type[_T],
    ) -> _T: ...

    def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json_data: Any = None,
        response_model: Any = None,
    ) -> Any:
        if isinstance(json_data, BaseModel):
            json_data = dump_model(json_data)
        attempts = self._attempts(method)
        for attempt in range(attempts):
            self._limiter.wait_sync()
            try:
                response = self._get_client().request(
                    method,
                    self._url(path),
                    params=prepare_params(params),
                    json=json_data,
                    headers=self._headers,
                    timeout=self._timeout,
                )
            except httpx2.HTTPError as exc:
                raise TransportError(
                    f"Could not reach the Portals API: {exc}", original=exc
                ) from exc
            self._limiter.observe(response.headers)
            try:
                return self._handle_response(response, response_model)
            except RateLimitError as exc:
                if attempt == attempts - 1:
                    raise
                self._limiter.cooldown(self._retry_delay(exc))
        raise AssertionError("unreachable")

    def close(self) -> None:
        client, self._client = self._client, None
        if self._owns_client and client is not None:
            client.close()


class AsyncTransport(BaseTransport):
    def __init__(
        self,
        api_key: str,
        *,
        base_url: str,
        timeout: float | httpx2.Timeout,
        client: httpx2.AsyncClient | None = None,
        rate_limiter: Pacer | None = None,
        max_retries: int = 2,
    ) -> None:
        super().__init__(
            api_key,
            base_url=base_url,
            timeout=timeout,
            rate_limiter=rate_limiter,
            max_retries=max_retries,
        )
        self._client = client
        self._owns_client = client is None
        self._lock = asyncio.Lock()

    async def _get_client(self) -> httpx2.AsyncClient:
        if self._client is None:
            async with self._lock:
                if self._client is None:
                    self._client = httpx2.AsyncClient(timeout=self._timeout)
        return self._client

    @overload
    async def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json_data: Any = None,
        response_model: None = None,
    ) -> Any: ...

    @overload
    async def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json_data: Any = None,
        response_model: type[_T],
    ) -> _T: ...

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json_data: Any = None,
        response_model: Any = None,
    ) -> Any:
        if isinstance(json_data, BaseModel):
            json_data = dump_model(json_data)
        attempts = self._attempts(method)
        for attempt in range(attempts):
            await self._limiter.wait_async()
            try:
                client = await self._get_client()
                response = await client.request(
                    method,
                    self._url(path),
                    params=prepare_params(params),
                    json=json_data,
                    headers=self._headers,
                    timeout=self._timeout,
                )
            except httpx2.HTTPError as exc:
                raise TransportError(
                    f"Could not reach the Portals API: {exc}", original=exc
                ) from exc
            self._limiter.observe(response.headers)
            try:
                return self._handle_response(response, response_model)
            except RateLimitError as exc:
                if attempt == attempts - 1:
                    raise
                self._limiter.cooldown(self._retry_delay(exc))
        raise AssertionError("unreachable")

    async def aclose(self) -> None:
        client, self._client = self._client, None
        if self._owns_client and client is not None:
            await client.aclose()
