# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.0] - 2026-12-14

API contract: 1.0.0

### Added

- Refreshed the vendored contract from upstream to 46 operations and 108 schemas (11 new
  operations, 21 new schemas), including offers on individual gifts, collection-offer
  lookup/status endpoints, and the cursor-based market feed.
- `client.gift_offers` resource for offers on individual gifts: `place`, `update`, `accept`,
  `cancel`, `reject`, `placed`, `received`, and `for_nft`.
- `client.offers.best()` and `client.offers.my()` for best collection offers and your active
  collection offers on a collection.
- `client.market.actions_after()` for gap-free market actions after an RFC 3339 cursor.
- `onchain_destination` parameter on `client.nfts.withdraw()` for withdrawing gifts minted on the
  TON blockchain, plus `hold_until` and on-chain withdrawal fields in withdrawal/transfer responses.
- `MarketConfig.withdrawal_fee`, `CollectionOffer.is_unsecured`, `CollectionOffer.available_nfts`,
  and `APIError.retry_after` / `ErrorResponse.retry_after`.
- New enum values: `NFTImportSource.ONCHAIN`, `DepositBonusClaimStatus.ELIGIBLE`,
  `TONWithdrawalStatus.ON_HOLD`, and `TONWithdrawalStatus.CANCELLED`.
- `RateLimiter` and automatic client-side pacing. The client learns the allowance from the
  `X-RateLimit-Limit` response header (1 rps on the free tier, 5 rps with 50 GRAM, 20 rps with
  100 GRAM) and spaces requests accordingly, so no configuration is needed to stay inside the
  tier. The rate can be pinned with `requests_per_second=` or a limiter can be shared between
  clients with `rate_limiter=`.
- Throttled read requests (`GET`, `HEAD`, `OPTIONS`) are repeated after the interval from
  `X-RateLimit-Reset`, up to `max_retries` times (default 2). Write requests are never repeated.
- `PortalsClient.rate_limiter` and `AsyncPortalsClient.rate_limiter` expose the limiter in use.

### Changed

- **Breaking:** `client.offers.all()` now returns a single `CollectionOffersResponse` with `offers`
  and `total_count`, matching the upstream response; `limit` defaults to 20 and accepts up to 100,
  and the new `offset` parameter accepts up to 10000.
- `MarketConfig` now requires `withdrawal_fee`.
- `client.nfts.withdraw()` accepts `onchain_destination` for on-chain gifts.
- `GiftOffer` and the new gift-offer models are exposed from `portals`; `CollectionOffer` includes
  both collection-offer item and create-response fields.

## [0.1.1] - 2026-10-31

API contract: 1.0.0

### Added

- Class-level annotations for `PortalsClient` and `AsyncPortalsClient` resources, so `help()`,
  `dir()`, and IDE completion list `arena`, `offers`, `collections`, `market`, `nfts`, `users`,
  and `wallet`.
- `ResponseValidationError.errors` exposing Pydantic field-level details.

### Changed

- `ResponseValidationError` messages now name the failing fields instead of only reporting that
  the payload did not match the expected model.

### Fixed

- `client.market.config()` no longer fails validation. The contract documents `cooldown` as a
  string, but the live API returns an integer (nanoseconds), so `MarketConfig.cooldown` now
  accepts both forms.

## [0.1.0] - 2026-10-31

API contract: 1.0.0

### Added

- Synchronous (`PortalsClient`) and asynchronous (`AsyncPortalsClient`) clients covering all 35
  operations in the Portals Partners API (`arena`, `offers`, `collections`, `market`, `nfts`,
  `users`, `wallet`).
- Generated Pydantic v2 models for every schema in the contract (`PortalsRequest` with
  `extra="forbid"`, `PortalsResponse` with `extra="allow"`, and `StrEnum` enums).
- Exact `Decimal` amount validation and string serialization (`Amount`), plus parsed RFC 3339
  `datetime` fields.
- Typed exception hierarchy (`AuthenticationError`, `AccessDeniedError`, `RateLimitError`,
  `MarketFeedUnavailableError`, `BetOutcomeUnknownError`, `TransportError`, `InvalidResponseError`,
  `ResponseValidationError`) and `RateLimit` header parsing.
- `portals.__api_version__` exposing the OpenAPI contract version used to generate the models.
- Vendored OpenAPI contract under `specs/partners.en.json` with `scripts/update_spec.py` and
  `scripts/generate_models.py`.

[Unreleased]: https://github.com/NicolasKingreen/portals-python/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/NicolasKingreen/portals-python/releases/tag/v0.2.0
[0.1.1]: https://github.com/NicolasKingreen/portals-python/releases/tag/v0.1.1
[0.1.0]: https://github.com/NicolasKingreen/portals-python/releases/tag/v0.1.0
