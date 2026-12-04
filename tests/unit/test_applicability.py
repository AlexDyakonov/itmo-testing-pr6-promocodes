from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from promo.domain import DiscountType, PromoCode, PromoError, Reason, ensure_applicable

pytestmark = pytest.mark.unit

T0 = datetime(2026, 12, 1, 0, 0, 0, tzinfo=timezone.utc)
T1 = datetime(2026, 12, 31, 23, 59, 59, tzinfo=timezone.utc)
SEC = timedelta(seconds=1)


def promo(**kw):
    base = dict(code="SALE", discount_type=DiscountType.PERCENT, value=Decimal("10"),
                valid_from=T0, valid_to=T1, min_order_amount=Decimal("1000.00"))
    base.update(kw)
    return PromoCode(**base)


@pytest.mark.parametrize("now", [T0, T0 + timedelta(days=10), T1])
def test_u4_period_boundaries_are_inclusive(now):
    ensure_applicable(promo(), Decimal("1000.00"), now)  # не бросает исключение


@pytest.mark.parametrize("now", [T0 - SEC, T1 + SEC])
def test_u4_outside_period_is_rejected(now):
    with pytest.raises(PromoError) as e:
        ensure_applicable(promo(), Decimal("5000.00"), now)
    assert e.value.reason == Reason.NOT_ACTIVE


@pytest.mark.parametrize("amount, ok", [
    (Decimal("999.99"), False),
    (Decimal("1000.00"), True),
    (Decimal("1000.01"), True),
])
def test_u5_minimum_order_amount_boundary(amount, ok):
    if ok:
        ensure_applicable(promo(), amount, T0)
    else:
        with pytest.raises(PromoError) as e:
            ensure_applicable(promo(), amount, T0)
        assert e.value.reason == Reason.BELOW_MIN_AMOUNT


def test_u5_without_minimum_any_amount_is_allowed():
    ensure_applicable(promo(min_order_amount=Decimal("0")), Decimal("0.01"), T0)
