from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum


KOPECK = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    """Денежная сумма с точностью до копейки, округление половины вверх."""
    return Decimal(value).quantize(KOPECK, rounding=ROUND_HALF_UP)


class DiscountType(str, Enum):
    PERCENT = "PERCENT"
    FIXED = "FIXED"


@dataclass(frozen=True)
class PromoCode:
    code: str
    discount_type: DiscountType
    value: Decimal
    valid_from: datetime
    valid_to: datetime


@dataclass(frozen=True)
class Quote:
    original_amount: Decimal
    discount: Decimal
    final_amount: Decimal


def calculate_discount(promo: PromoCode, current_amount: Decimal) -> Decimal:
    if promo.discount_type == DiscountType.PERCENT:
        discount = money(current_amount * promo.value / Decimal(100))
    else:
        discount = money(promo.value)
    return min(discount, money(current_amount))


def quote(promo: PromoCode, current_amount: Decimal) -> Quote:
    original = money(current_amount)
    discount = calculate_discount(promo, original)
    return Quote(original, discount, original - discount)
