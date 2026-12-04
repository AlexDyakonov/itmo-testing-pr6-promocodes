from datetime import datetime, timezone
from decimal import Decimal

import pytest

from promo.domain import DiscountType, PromoCode, calculate_discount, quote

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


def test_u2_fixed_discount_is_subtracted_from_current_amount():
    p = promo(DiscountType.FIXED, "300")
    assert calculate_discount(p, Decimal("1000.00")) == Decimal("300.00")


@pytest.mark.parametrize("amount, expected", [
    (Decimal("299.99"), Decimal("299.99")),  # скидка больше стоимости -> итог 0, а не -0.01
    (Decimal("300.00"), Decimal("300.00")),  # граница: итог ровно 0
    (Decimal("300.01"), Decimal("300.00")),  # итог 0.01
])
def test_u2_final_amount_never_below_zero(amount, expected):
    p = promo(DiscountType.FIXED, "300")
    discount = calculate_discount(p, amount)
    assert discount == expected
    assert amount - discount >= 0


def test_u2_percent_100_gives_zero_final_amount():
    p = promo(DiscountType.PERCENT, "100")
    assert calculate_discount(p, Decimal("999.99")) == Decimal("999.99")


def test_u3_quote_contains_original_discount_and_final():
    p = promo(DiscountType.FIXED, "250")
    q = quote(p, Decimal("1000.00"))
    assert (q.original_amount, q.discount, q.final_amount) == (Decimal("1000.00"), Decimal("250.00"), Decimal("750.00"))
