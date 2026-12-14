from __future__ import annotations

from collections.abc import Sequence
from typing import Literal
from urllib.parse import quote

from .._models import Amount
from .._transport import AsyncTransport, SyncTransport
from ..models import (
    AcceptOfferRequest,
    BestOfferQuery,
    BestOffersRequest,
    BestOffersResponse,
    BulkUpdateOfferItem,
    BulkUpdateOffersRequest,
    BulkUpdateOffersResponse,
    CancelOfferRequest,
    CollectionOffer,
    CollectionOffersResponse,
    CreateOfferRequest,
    MyCollectionOffersResponse,
    OfferAttribute,
    OfferCollectionsResponse,
)
from ._helpers import amount as _amount
from ._helpers import batch


class CollectionOffers:
    """Synchronous collection offers resource (`/partners/collection-offers/*`)."""

    def __init__(self, transport: SyncTransport) -> None:
        self._transport = transport

    def create(
        self,
        *,
        collection_id: str,
        amount: Amount | str,
        max_nfts: int,
        attributes: Sequence[OfferAttribute] | None = None,
        expiration_days: Literal[1, 7] | None = None,
    ) -> CollectionOffer:
        """Create a collection or trait offer."""
        request = CreateOfferRequest(
            collection_id=collection_id,
            amount=_amount(amount),
            max_nfts=max_nfts,
            attributes=list(attributes) if attributes is not None else None,
            expiration_days=expiration_days,
        )
        return self._transport.request(
            "POST",
            "/partners/collection-offers/",
            json_data=request,
            response_model=CollectionOffer,
        )

    def bulk_update(self, offers: Sequence[BulkUpdateOfferItem]) -> BulkUpdateOffersResponse:
        """Update up to 50 collection offers in a single request."""
        items = list(batch(offers, "offers"))
        if len({item.id for item in items}) != len(items):
            raise ValueError("offers must not contain duplicate IDs")
        request = BulkUpdateOffersRequest(offers=items)
        return self._transport.request(
            "POST",
            "/partners/collection-offers/bulk/update",
            json_data=request,
            response_model=BulkUpdateOffersResponse,
        )

    def cancel(self, offer_id: str) -> None:
        """Cancel an active collection offer by ID."""
        request = CancelOfferRequest(id=offer_id)
        self._transport.request("POST", "/partners/collection-offers/cancel", json_data=request)

    def collections(self) -> OfferCollectionsResponse:
        """List collections that currently have active offers from the authenticated user."""
        return self._transport.request(
            "GET",
            "/partners/collection-offers/collections",
            response_model=OfferCollectionsResponse,
        )

    def best(self, items: Sequence[BestOfferQuery]) -> BestOffersResponse:
        """Find the best collection offer for each gift (1 to 100 items)."""
        queries = list(batch(items, "items", maximum=100))
        for item in queries:
            if not item.collection_id or not item.model or not item.backdrop:
                raise ValueError("each item requires collection_id, model, and backdrop")
        request = BestOffersRequest(items=queries)
        return self._transport.request(
            "POST",
            "/partners/collection-offers/best",
            json_data=request,
            response_model=BestOffersResponse,
        )

    def my(
        self,
        collection_id: str,
        *,
        limit: int | None = 20,
        offset: int | None = None,
        state: Literal["all", "active", "inactive"] | None = None,
    ) -> MyCollectionOffersResponse:
        """List your offers on a collection with a balance summary."""
        _validate_page(limit, offset)
        path = f"/partners/collection-offers/{quote(collection_id, safe='')}/my"
        return self._transport.request(
            "GET",
            path,
            params={"limit": limit, "offset": offset, "state": state},
            response_model=MyCollectionOffersResponse,
        )

    def all(
        self,
        collection_id: str,
        *,
        limit: int | None = 20,
        offset: int | None = None,
        scope: Literal["broad", "trait"] | None = None,
    ) -> CollectionOffersResponse:
        """List active offers for a collection."""
        _validate_page(limit, offset)
        path = f"/partners/collection-offers/{quote(collection_id, safe='')}/all"
        return self._transport.request(
            "GET",
            path,
            params={"limit": limit, "offset": offset, "scope": scope},
            response_model=CollectionOffersResponse,
        )

    def top(
        self, collection_id: str, *, scope: Literal["broad", "trait"] | None = None
    ) -> CollectionOffer:
        """Fetch the highest active offer for a collection."""
        path = f"/partners/collection-offers/{quote(collection_id, safe='')}/top"
        return self._transport.request(
            "GET", path, params={"scope": scope}, response_model=CollectionOffer
        )

    def accept(self, offer_id: str, *, amount: Amount | str, nft_ids: Sequence[str]) -> None:
        """Accept a collection offer by selling 1 to 50 distinct owned NFTs into it."""
        ids = list(batch(nft_ids, "nft_ids"))
        if len(set(ids)) != len(ids):
            raise ValueError("nft_ids must not contain duplicates")
        request = AcceptOfferRequest(amount=_amount(amount), nft_ids=ids)
        path = f"/partners/collection-offers/{quote(offer_id, safe='')}/accept"
        self._transport.request("POST", path, json_data=request)


class AsyncCollectionOffers:
    """Asynchronous collection offers resource (`/partners/collection-offers/*`)."""

    def __init__(self, transport: AsyncTransport) -> None:
        self._transport = transport

    async def create(
        self,
        *,
        collection_id: str,
        amount: Amount | str,
        max_nfts: int,
        attributes: Sequence[OfferAttribute] | None = None,
        expiration_days: Literal[1, 7] | None = None,
    ) -> CollectionOffer:
        """Create a collection or trait offer."""
        request = CreateOfferRequest(
            collection_id=collection_id,
            amount=_amount(amount),
            max_nfts=max_nfts,
            attributes=list(attributes) if attributes is not None else None,
            expiration_days=expiration_days,
        )
        return await self._transport.request(
            "POST",
            "/partners/collection-offers/",
            json_data=request,
            response_model=CollectionOffer,
        )

    async def bulk_update(self, offers: Sequence[BulkUpdateOfferItem]) -> BulkUpdateOffersResponse:
        """Update up to 50 collection offers in a single request."""
        items = list(batch(offers, "offers"))
        if len({item.id for item in items}) != len(items):
            raise ValueError("offers must not contain duplicate IDs")
        request = BulkUpdateOffersRequest(offers=items)
        return await self._transport.request(
            "POST",
            "/partners/collection-offers/bulk/update",
            json_data=request,
            response_model=BulkUpdateOffersResponse,
        )

    async def cancel(self, offer_id: str) -> None:
        """Cancel an active collection offer by ID."""
        request = CancelOfferRequest(id=offer_id)
        await self._transport.request(
            "POST", "/partners/collection-offers/cancel", json_data=request
        )

    async def collections(self) -> OfferCollectionsResponse:
        """List collections that currently have active offers from the authenticated user."""
        return await self._transport.request(
            "GET",
            "/partners/collection-offers/collections",
            response_model=OfferCollectionsResponse,
        )

    async def best(self, items: Sequence[BestOfferQuery]) -> BestOffersResponse:
        """Find the best collection offer for each gift (1 to 100 items)."""
        queries = list(batch(items, "items", maximum=100))
        for item in queries:
            if not item.collection_id or not item.model or not item.backdrop:
                raise ValueError("each item requires collection_id, model, and backdrop")
        request = BestOffersRequest(items=queries)
        return await self._transport.request(
            "POST",
            "/partners/collection-offers/best",
            json_data=request,
            response_model=BestOffersResponse,
        )

    async def my(
        self,
        collection_id: str,
        *,
        limit: int | None = 20,
        offset: int | None = None,
        state: Literal["all", "active", "inactive"] | None = None,
    ) -> MyCollectionOffersResponse:
        """List your offers on a collection with a balance summary."""
        _validate_page(limit, offset)
        path = f"/partners/collection-offers/{quote(collection_id, safe='')}/my"
        return await self._transport.request(
            "GET",
            path,
            params={"limit": limit, "offset": offset, "state": state},
            response_model=MyCollectionOffersResponse,
        )

    async def all(
        self,
        collection_id: str,
        *,
        limit: int | None = 20,
        offset: int | None = None,
        scope: Literal["broad", "trait"] | None = None,
    ) -> CollectionOffersResponse:
        """List active offers for a collection."""
        _validate_page(limit, offset)
        path = f"/partners/collection-offers/{quote(collection_id, safe='')}/all"
        return await self._transport.request(
            "GET",
            path,
            params={"limit": limit, "offset": offset, "scope": scope},
            response_model=CollectionOffersResponse,
        )

    async def top(
        self, collection_id: str, *, scope: Literal["broad", "trait"] | None = None
    ) -> CollectionOffer:
        """Fetch the highest active offer for a collection."""
        path = f"/partners/collection-offers/{quote(collection_id, safe='')}/top"
        return await self._transport.request(
            "GET", path, params={"scope": scope}, response_model=CollectionOffer
        )

    async def accept(self, offer_id: str, *, amount: Amount | str, nft_ids: Sequence[str]) -> None:
        """Accept a collection offer by selling 1 to 50 distinct owned NFTs into it."""
        ids = list(batch(nft_ids, "nft_ids"))
        if len(set(ids)) != len(ids):
            raise ValueError("nft_ids must not contain duplicates")
        request = AcceptOfferRequest(amount=_amount(amount), nft_ids=ids)
        path = f"/partners/collection-offers/{quote(offer_id, safe='')}/accept"
        await self._transport.request("POST", path, json_data=request)


def _validate_page(limit: int | None, offset: int | None) -> None:
    if limit is not None and not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    if offset is not None and not 0 <= offset <= 10000:
        raise ValueError("offset must be between 0 and 10000")
