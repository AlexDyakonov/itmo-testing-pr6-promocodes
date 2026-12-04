from dataclasses import dataclass, field
from decimal import Decimal


@dataclass(frozen=True)
class OrderPricing:
    """Сведения о заказе, которые сервис получает от Pricing Service."""
    order_id: str
    current_amount: Decimal
    applied_discounts: list = field(default_factory=list)
