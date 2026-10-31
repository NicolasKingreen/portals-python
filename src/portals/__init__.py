"""Typed synchronous and asynchronous Python client for the Portals Partners API."""

from . import models as _models
from ._contract import __api_version__
from ._models import Amount, RateLimit
from ._ratelimit import RateLimiter
from ._version import __version__
from .client import AsyncPortalsClient, PortalsClient
from .exceptions import (
    AccessDeniedError,
    APIError,
    AuthenticationError,
    BetOutcomeUnknownError,
    InvalidResponseError,
    MarketFeedUnavailableError,
    PortalsError,
    RateLimitError,
    ResponseValidationError,
    TransportError,
)
from .models import *  # noqa: F403

__all__ = [
    "AccessDeniedError",
    "APIError",
    "Amount",
    "AsyncPortalsClient",
    "AuthenticationError",
    "BetOutcomeUnknownError",
    "InvalidResponseError",
    "MarketFeedUnavailableError",
    "PortalsClient",
    "PortalsError",
    "RateLimit",
    "RateLimitError",
    "RateLimiter",
    "ResponseValidationError",
    "TransportError",
    "__api_version__",
    "__version__",
    *_models.__all__,
]
