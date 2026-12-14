from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import TypeAdapter, ValidationError

import portals
from portals import (
    Amount,
    ArenaBetRequest,
    BuyDetail,
    ErrorResponse,
    NFTStatus,
    RateLimit,
    Wallet,
)
from portals._models import PortalsModel, PortalsRequest, PortalsResponse

_amount_adapter: TypeAdapter[Decimal] = TypeAdapter(Amount)


def test_amount_accepts_decimal_and_string() -> None:
    assert _amount_adapter.validate_python("12.50") == Decimal("12.50")
    assert _amount_adapter.validate_python(Decimal("0.00000001")) == Decimal("0.00000001")
    assert _amount_adapter.dump_python(Decimal("0.00000001")) == "0.00000001"
    assert _amount_adapter.dump_python(Decimal("12.50")) == "12.50"


@pytest.mark.parametrize(
    "bad_value",
    [12.5, 10, True, None, "not-a-number", "NaN", "Infinity", "-Infinity", Decimal("NaN")],
)
def test_amount_rejects_non_decimal_or_non_finite(bad_value: object) -> None:
    with pytest.raises(ValidationError):
        _amount_adapter.validate_python(bad_value)


def test_request_models_forbid_extra_fields() -> None:
    detail = BuyDetail(id="nft-1", price="10.5")
    assert isinstance(detail, PortalsRequest)
    assert isinstance(detail, PortalsModel)
    assert detail.price == Decimal("10.5")

    with pytest.raises(ValidationError):
        BuyDetail(id="nft-1", price="10.5", pirce="10.5")  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        ArenaBetRequest(room_id=1, bet_type="ton", amount="5", extra_field=1)  # type: ignore[call-arg]


def test_response_models_allow_extra_fields() -> None:
    wallet = Wallet.model_validate(
        {"balance": "100.25", "frozen_funds": "5.00", "future_field": "kept"}
    )
    assert isinstance(wallet, PortalsResponse)
    assert isinstance(wallet, PortalsModel)
    assert wallet.balance == Decimal("100.25")
    assert wallet.frozen_funds == Decimal("5.00")
    assert wallet.model_extra == {"future_field": "kept"}

    err = ErrorResponse.model_validate({"code": "ERR", "message": "oops", "trace_id": "abc"})
    assert err.model_extra == {"trace_id": "abc"}


def test_strenum_formats_as_value() -> None:
    value: str = NFTStatus.LISTED
    assert value == "listed"
    assert str(NFTStatus.LISTED) == "listed"
    assert f"{NFTStatus.LISTED}" == "listed"


def test_rate_limit_from_headers() -> None:
    rl = RateLimit.from_headers(
        {
            "X-RateLimit-Limit": "120",
            "x-ratelimit-remaining": "119",
            "X-Ratelimit-Reset": "45",
        }
    )
    assert rl == RateLimit(limit=120, remaining=119, reset_seconds=45)
    assert RateLimit.from_headers({}) is None
    assert RateLimit.from_headers({"X-RateLimit-Limit": "not-an-int"}) is None


def test_package_versions_exposed() -> None:
    from importlib.metadata import version

    assert portals.__version__ == version("portals-api")
    assert portals.__api_version__ == "1.0.0"


def test_market_config_accepts_live_cooldown_type() -> None:
    """The live API returns `cooldown` as an integer although the contract says string."""
    payload = {
        "commission": "0.02",
        "user_cashback": "0",
        "deposit_wallet": "UQAE88HHexampleDaXai6gtwi",
        "usd_course": "1.17",
        "rub_course": "94.1",
        "cooldown": 60000000000,
        "withdrawal_fee": "1.5",
    }

    config = portals.MarketConfig.model_validate(payload)
    assert config.cooldown == 60000000000
    assert config.commission == Decimal("0.02")
    assert config.withdrawal_fee == Decimal("1.5")
    assert config.deposit_wallet == payload["deposit_wallet"]

    config = portals.MarketConfig.model_validate({**payload, "cooldown": "60000000000"})
    assert config.cooldown == "60000000000"


def test_new_contract_enum_values() -> None:
    assert portals.NFTImportSource.ONCHAIN.value == "onchain"
    assert portals.DepositBonusClaimStatus.ELIGIBLE.value == "eligible"
    assert portals.TONWithdrawalStatus.ON_HOLD.value == "on_hold"
    assert portals.TONWithdrawalStatus.CANCELLED.value == "cancelled"


def test_onchain_import_source_is_valid() -> None:
    nft = portals.NFT.model_validate(
        {
            "attributes": [],
            "collection_id": "col-1",
            "external_collection_number": 7,
            "id": "nft-1",
            "is_owned": False,
            "name": "Plush",
            "photo_url": "https://example.test/n.png",
            "status": "listed",
            "import_source": "onchain",
            "ton_address": "EQD...",
        }
    )
    assert nft.import_source is portals.NFTImportSource.ONCHAIN
    assert nft.ton_address == "EQD..."
