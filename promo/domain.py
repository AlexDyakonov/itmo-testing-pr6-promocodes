from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum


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
        discount = current_amount * promo.value / Decimal(100)
        discount = discount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    else:
        discount = promo.value
    return min(discount, current_amount)


def quote(promo: PromoCode, current_amount: Decimal) -> Quote:
    discount = calculate_discount(promo, current_amount)
    return Quote(current_amount, discount, current_amount - discount)
