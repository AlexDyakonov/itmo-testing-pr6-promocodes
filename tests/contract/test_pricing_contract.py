"""Contract-тесты: ожидания promo-service от ответа Pricing Service.

Эталон взаимодействия лежит в contracts/pricing-service.order-pricing.json.
Тот же файл раздаёт заглушка Pricing Service в системных тестах.
"""
import copy
import json
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from promo.pricing import OrderPricing, PricingClient, PricingError, PricingFailure

pytestmark = pytest.mark.contract

CONTRACT = json.loads((Path(__file__).parents[2] / "contracts" / "pricing-service.order-pricing.json")
                      .read_text(encoding="utf-8"))
ORDER_ID = CONTRACT["response"]["body"]["orderId"]


def client_returning(status=200, body=None, seen=None, exc=None):
    def handler(request: httpx.Request):
        if seen is not None:
            seen.append(request)
        if exc is not None:
            raise exc
        return httpx.Response(status, json=body)
    http = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://pricing.test")
    return PricingClient(http)


def body(**changes):
    b = copy.deepcopy(CONTRACT["response"]["body"])
    for k, v in changes.items():
        if v is ...:
            b.pop(k)
        else:
            b[k] = v
    return b


def test_c1_reference_response_is_read_into_model():
    order = client_returning(body=body()).get_order(ORDER_ID)
    assert order == OrderPricing(order_id="o-1001", current_amount=Decimal("2499.90"),
                                 applied_discounts=["LOYALTY5"])


def test_c2_request_matches_contract():
    seen = []
    client_returning(body=body(), seen=seen).get_order(ORDER_ID)
    req = seen[0]
    assert req.method == CONTRACT["request"]["method"]
    assert req.url.path == CONTRACT["request"]["path"]
    assert req.headers["accept"] == "application/json"


def test_c3_empty_discounts_list_is_valid():
    order = client_returning(body=body(appliedDiscounts=[])).get_order(ORDER_ID)
    assert order.applied_discounts == []


@pytest.mark.parametrize("bad", [
    body(currentAmount=...),             # обязательное поле отсутствует
    body(currentAmount=None),            # null
    body(currentAmount="-1.00"),         # отрицательная стоимость
    body(currentAmount="12.345"),        # больше двух знаков
    body(currentAmount="abc"),           # не число
    body(appliedDiscounts=...),          # нет информации о скидках
    body(appliedDiscounts=[{"type": "PERCENT"}]),  # скидка без code
    body(currency="USD"),                # другая валюта
    body(orderId="o-9999"),              # ответ о другом заказе
])
def test_c4_contract_violations_are_reported_not_crashed(bad):
    with pytest.raises(PricingError) as e:
        client_returning(body=bad).get_order(ORDER_ID)
    assert e.value.failure == PricingFailure.CONTRACT_VIOLATION


def test_c5_404_means_order_not_found():
    with pytest.raises(PricingError) as e:
        client_returning(status=404, body={"error": "not found"}).get_order(ORDER_ID)
    assert e.value.failure == PricingFailure.ORDER_NOT_FOUND


@pytest.mark.parametrize("kw", [dict(status=503, body={}), dict(status=500, body={}),
                                dict(exc=httpx.ReadTimeout("timeout")), dict(exc=httpx.ConnectError("refused"))])
def test_c6_server_errors_and_timeouts_mean_unavailable(kw):
    with pytest.raises(PricingError) as e:
        client_returning(**kw).get_order(ORDER_ID)
    assert e.value.failure == PricingFailure.UNAVAILABLE
