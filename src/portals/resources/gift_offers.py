from __future__ import annotations

from typing import Literal
from urllib.parse import quote

from .._models import Amount
from .._transport import AsyncTransport, SyncTransport
from ..models import (
    AcceptGiftOfferRequest,
    GiftOfferInput,
    GiftOfferRequest,
    GiftOffersResponse,
    PlacedOffersResponse,
    ReceivedOffersResponse,
    UpdateGiftOfferRequest,
)
from ._helpers import amount as _amount


class GiftOffers:
    """Synchronous gift offers resource (`/partners/offers/*`)."""

    def __init__(self, transport: SyncTransport) -> None:
        self._transport = transport

    def place(
        self,
        *,
        nft_id: str,
        offer_price: Amount | str,
        expiration_days: Literal[1, 7] | None = None,
    ) -> None:
        """Place an offer on another user's gift."""
        request = GiftOfferRequest(
            offer=GiftOfferInput(
                nft_id=nft_id,
                offer_price=_amount(offer_price),
                expiration_days=expiration_days,
            )
        )
        self._transport.request("POST", "/partners/offers/", json_data=request)

    def update(
        self,
        offer_id: str,
        *,
        amount: Amount | str,
        expiration_days: Literal[0, 1, 7] | None = None,
    ) -> None:
        """Update the amount and/or expiration of an offer you placed."""
        request = UpdateGiftOfferRequest(amount=_amount(amount), expiration_days=expiration_days)
        path = f"/partners/offers/{quote(offer_id, safe='')}"
        self._transport.request("PATCH", path, json_data=request)

    def accept(self, offer_id: str, *, amount: Amount | str) -> None:
        """Accept an offer received on your gift at its current amount."""
        request = AcceptGiftOfferRequest(amount=_amount(amount))
        path = f"/partners/offers/{quote(offer_id, safe='')}/accept"
        self._transport.request("POST", path, json_data=request)

    def cancel(self, offer_id: str) -> None:
        """Cancel an offer you placed."""
        path = f"/partners/offers/{quote(offer_id, safe='')}/cancel"
        self._transport.request("POST", path)

    def reject(self, offer_id: str) -> None:
        """Reject an offer received on your gift."""
        path = f"/partners/offers/{quote(offer_id, safe='')}/reject"
        self._transport.request("POST", path)

    def placed(
        self,
        *,
        limit: int | None = 10,
        offset: int | None = None,
    ) -> PlacedOffersResponse:
        """List active offers you placed on other users' gifts."""
        _validate_limit(limit)
        return self._transport.request(
            "GET",
            "/partners/offers/placed",
            params={"limit": limit, "offset": offset},
            response_model=PlacedOffersResponse,
        )

    def received(
        self,
        *,
        limit: int | None = 10,
        offset: int | None = None,
    ) -> ReceivedOffersResponse:
        """List your gifts that have active offers, with their highest offers."""
        _validate_limit(limit)
        return self._transport.request(
            "GET",
            "/partners/offers/received",
            params={"limit": limit, "offset": offset},
            response_model=ReceivedOffersResponse,
        )

    def for_nft(self, nft_id: str) -> GiftOffersResponse:
        """List up to 10 active offers on one of your gifts."""
        path = f"/partners/offers/nft/{quote(nft_id, safe='')}"
        return self._transport.request("GET", path, response_model=GiftOffersResponse)


class AsyncGiftOffers:
    """Asynchronous gift offers resource (`/partners/offers/*`)."""

    def __init__(self, transport: AsyncTransport) -> None:
        self._transport = transport

    async def place(
        self,
        *,
        nft_id: str,
        offer_price: Amount | str,
        expiration_days: Literal[1, 7] | None = None,
    ) -> None:
        """Place an offer on another user's gift."""
        request = GiftOfferRequest(
            offer=GiftOfferInput(
                nft_id=nft_id,
                offer_price=_amount(offer_price),
                expiration_days=expiration_days,
            )
        )
        await self._transport.request("POST", "/partners/offers/", json_data=request)

    async def update(
        self,
        offer_id: str,
        *,
        amount: Amount | str,
        expiration_days: Literal[0, 1, 7] | None = None,
    ) -> None:
        """Update the amount and/or expiration of an offer you placed."""
        request = UpdateGiftOfferRequest(amount=_amount(amount), expiration_days=expiration_days)
        path = f"/partners/offers/{quote(offer_id, safe='')}"
        await self._transport.request("PATCH", path, json_data=request)

    async def accept(self, offer_id: str, *, amount: Amount | str) -> None:
        """Accept an offer received on your gift at its current amount."""
        request = AcceptGiftOfferRequest(amount=_amount(amount))
        path = f"/partners/offers/{quote(offer_id, safe='')}/accept"
        await self._transport.request("POST", path, json_data=request)

    async def cancel(self, offer_id: str) -> None:
        """Cancel an offer you placed."""
        path = f"/partners/offers/{quote(offer_id, safe='')}/cancel"
        await self._transport.request("POST", path)

    async def reject(self, offer_id: str) -> None:
        """Reject an offer received on your gift."""
        path = f"/partners/offers/{quote(offer_id, safe='')}/reject"
        await self._transport.request("POST", path)

    async def placed(
        self,
        *,
        limit: int | None = 10,
        offset: int | None = None,
    ) -> PlacedOffersResponse:
        """List active offers you placed on other users' gifts."""
        _validate_limit(limit)
        return await self._transport.request(
            "GET",
            "/partners/offers/placed",
            params={"limit": limit, "offset": offset},
            response_model=PlacedOffersResponse,
        )

    async def received(
        self,
        *,
        limit: int | None = 10,
        offset: int | None = None,
    ) -> ReceivedOffersResponse:
        """List your gifts that have active offers, with their highest offers."""
        _validate_limit(limit)
        return await self._transport.request(
            "GET",
            "/partners/offers/received",
            params={"limit": limit, "offset": offset},
            response_model=ReceivedOffersResponse,
        )

    async def for_nft(self, nft_id: str) -> GiftOffersResponse:
        """List up to 10 active offers on one of your gifts."""
        path = f"/partners/offers/nft/{quote(nft_id, safe='')}"
        return await self._transport.request("GET", path, response_model=GiftOffersResponse)


def _validate_limit(limit: int | None) -> None:
    if limit is not None and not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
