from dataclasses import dataclass, field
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


class Reason(str, Enum):
    NOT_FOUND = "PROMO_NOT_FOUND"
    NOT_ACTIVE = "PROMO_NOT_ACTIVE"
    BELOW_MIN_AMOUNT = "ORDER_BELOW_MIN_AMOUNT"
    LIMIT_EXHAUSTED = "PROMO_LIMIT_EXHAUSTED"
    ALREADY_USED_BY_USER = "PROMO_ALREADY_USED_BY_USER"
    INCOMPATIBLE = "PROMO_INCOMPATIBLE_WITH_DISCOUNT"


class PromoError(Exception):
    def __init__(self, reason: Reason, message: str):
        super().__init__(message)
        self.reason = reason
        self.message = message


@dataclass(frozen=True)
class PromoCode:
    code: str
    discount_type: DiscountType
    value: Decimal
    valid_from: datetime
    valid_to: datetime
    min_order_amount: Decimal = Decimal("0")
    total_limit: int | None = None
    once_per_user: bool = False
    exclusive: bool = False


@dataclass(frozen=True)
class Usage:
    count: int = 0
    users: frozenset = field(default_factory=frozenset)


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


def ensure_applicable(promo: PromoCode, current_amount: Decimal, now: datetime) -> None:
    if not (promo.valid_from <= now <= promo.valid_to):
        raise PromoError(Reason.NOT_ACTIVE, "Промокод вне периода действия")
    if current_amount < promo.min_order_amount:
        raise PromoError(Reason.BELOW_MIN_AMOUNT,
                         f"Сумма заказа меньше минимальной {promo.min_order_amount}")


def ensure_usage_allowed(promo: PromoCode, usage: Usage, user_id: str, applied_discounts: list) -> None:
    if promo.total_limit is not None and usage.count >= promo.total_limit:
        raise PromoError(Reason.LIMIT_EXHAUSTED, "Лимит использований промокода исчерпан")
    if promo.once_per_user and user_id in usage.users:
        raise PromoError(Reason.ALREADY_USED_BY_USER, "Пользователь уже использовал этот промокод")
    if promo.exclusive and applied_discounts:
        raise PromoError(Reason.INCOMPATIBLE, "Промокод несовместим с уже применённой скидкой")
