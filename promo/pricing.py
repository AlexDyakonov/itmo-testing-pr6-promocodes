import re
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

import httpx


@dataclass(frozen=True)
class OrderPricing:
    """Сведения о заказе, которые сервис получает от Pricing Service."""
    order_id: str
    current_amount: Decimal
    applied_discounts: list = field(default_factory=list)


class PricingFailure(str, Enum):
    ORDER_NOT_FOUND = "ORDER_NOT_FOUND"
    UNAVAILABLE = "PRICING_UNAVAILABLE"
    CONTRACT_VIOLATION = "PRICING_CONTRACT_VIOLATION"


class PricingError(Exception):
    def __init__(self, failure: PricingFailure, message: str):
        super().__init__(message)
        self.failure = failure
        self.message = message


AMOUNT = re.compile(r"^\d+(\.\d{1,2})?$")


class PricingClient:
    """HTTP-клиент Pricing Service. Формат ответа — contracts/pricing-service.order-pricing.json."""

    def __init__(self, http: httpx.Client):
        self.http = http

    def get_order(self, order_id: str) -> OrderPricing:
        try:
            resp = self.http.get(f"/api/v1/orders/{order_id}/pricing", headers={"Accept": "application/json"})
        except httpx.HTTPError as e:
            raise PricingError(PricingFailure.UNAVAILABLE, f"Pricing Service недоступен: {e}") from e
        if resp.status_code == 404:
            raise PricingError(PricingFailure.ORDER_NOT_FOUND, f"Заказ {order_id} не найден")
        if resp.status_code >= 500:
            raise PricingError(PricingFailure.UNAVAILABLE, f"Pricing Service ответил {resp.status_code}")
        if resp.status_code != 200:
            raise PricingError(PricingFailure.CONTRACT_VIOLATION, f"Неожиданный статус {resp.status_code}")
        try:
            return self._parse(resp.json(), order_id)
        except (ValueError, TypeError, KeyError) as e:
            raise PricingError(PricingFailure.CONTRACT_VIOLATION, f"Ответ нарушает контракт: {e}") from e

    @staticmethod
    def _parse(body: dict, order_id: str) -> OrderPricing:
        if body["orderId"] != order_id:
            raise ValueError("orderId не совпадает с запрошенным")
        if body["currency"] != "RUB":
            raise ValueError("ожидается валюта RUB")
        amount = body["currentAmount"]
        if not isinstance(amount, str) or not AMOUNT.match(amount):
            raise ValueError("currentAmount должен быть строкой с суммой >= 0 и не более двух знаков")
        discounts = body["appliedDiscounts"]
        if not isinstance(discounts, list):
            raise ValueError("appliedDiscounts должен быть массивом")
        codes = []
        for d in discounts:
            code = d.get("code") if isinstance(d, dict) else None
            if not isinstance(code, str) or not code:
                raise ValueError("у применённой скидки нет code")
            codes.append(code)
        return OrderPricing(order_id=order_id, current_amount=Decimal(amount), applied_discounts=codes)
