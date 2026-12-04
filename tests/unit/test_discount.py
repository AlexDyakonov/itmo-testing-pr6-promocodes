from datetime import datetime, timezone
from decimal import Decimal

import pytest

from promo.domain import DiscountType, PromoCode, calculate_discount

pytestmark = pytest.mark.unit

T0 = datetime(2026, 12, 1, tzinfo=timezone.utc)
T1 = datetime(2026, 12, 31, 23, 59, 59, tzinfo=timezone.utc)


def promo(discount_type, value, **kw):
    return PromoCode(code="SALE", discount_type=discount_type, value=Decimal(value),
                     valid_from=T0, valid_to=T1, **kw)


def test_u1_percent_discount_is_taken_from_current_amount():
    p = promo(DiscountType.PERCENT, "10")
    assert calculate_discount(p, Decimal("1500.00")) == Decimal("150.00")


def test_u1_percent_discount_is_rounded_to_kopecks_half_up():
    p = promo(DiscountType.PERCENT, "15")
    # 15% от 333.33 = 49.9995 -> 50.00
    assert calculate_discount(p, Decimal("333.33")) == Decimal("50.00")
