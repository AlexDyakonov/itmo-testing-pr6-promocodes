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


def calculate_discount(promo: PromoCode, current_amount: Decimal) -> Decimal:
    discount = current_amount * promo.value / Decimal(100)
    return discount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
