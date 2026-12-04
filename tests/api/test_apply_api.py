from datetime import datetime, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from promo.api import create_app
from promo.domain import DiscountType, PromoCode
from promo.pricing import OrderPricing, PricingError, PricingFailure
from promo.repository import InMemoryPromoRepository
from promo.service import PromoService

pytestmark = pytest.mark.api

NOW = datetime(2026, 12, 15, tzinfo=timezone.utc)
URL = "/api/v1/promocodes/apply"


class FakePricing:
    def __init__(self):
        self.orders = {
            "o1": OrderPricing("o1", Decimal("2000.00"), []),
            "o2": OrderPricing("o2", Decimal("2000.00"), ["LOYALTY5"]),
        }
        self.down = False

    def get_order(self, order_id):
        if self.down:
            raise PricingError(PricingFailure.UNAVAILABLE, "down")
        if order_id not in self.orders:
            raise PricingError(PricingFailure.ORDER_NOT_FOUND, "nf")
        return self.orders[order_id]


@pytest.fixture
def env():
    repo = InMemoryPromoRepository()
    period = dict(valid_from=datetime(2026, 12, 1, tzinfo=timezone.utc), valid_to=datetime(2026, 12, 31, tzinfo=timezone.utc))
    repo.add(PromoCode("FIX500", DiscountType.FIXED, Decimal("500"), **period, min_order_amount=Decimal("1000")))
    repo.add(PromoCode("ONCE10", DiscountType.PERCENT, Decimal("10"), **period, once_per_user=True))
    repo.add(PromoCode("SOLO20", DiscountType.PERCENT, Decimal("20"), **period, exclusive=True))
    repo.add(PromoCode("OLD", DiscountType.PERCENT, Decimal("10"),
                       valid_from=datetime(2026, 1, 1, tzinfo=timezone.utc), valid_to=datetime(2026, 11, 30, tzinfo=timezone.utc)))
    pricing = FakePricing()
    client = TestClient(create_app(PromoService(repo, pricing, clock=lambda: NOW)))
    return client, pricing


def usage(client, code):
    return client.get(f"/api/v1/promocodes/{code}/usage").json()["usedCount"]


def test_a1_successful_apply_returns_amounts(env):
    client, _ = env
    r = client.post(URL, json={"code": "FIX500", "userId": "u1", "orderId": "o1"})
    assert r.status_code == 200
    assert r.json() == {"orderId": "o1", "code": "FIX500", "originalAmount": "2000.00",
                        "discount": "500.00", "finalAmount": "1500.00"}
    assert usage(client, "FIX500") == 1


def test_a2_repeated_use_by_same_user_is_conflict_and_counter_unchanged(env):
    client, _ = env
    assert client.post(URL, json={"code": "ONCE10", "userId": "u1", "orderId": "o1"}).status_code == 200
    r = client.post(URL, json={"code": "ONCE10", "userId": "u1", "orderId": "o1"})
    assert r.status_code == 409
    assert r.json()["error"] == "PROMO_ALREADY_USED_BY_USER"
    assert usage(client, "ONCE10") == 1


def test_a3_incompatible_with_existing_discount(env):
    client, _ = env
    r = client.post(URL, json={"code": "SOLO20", "userId": "u1", "orderId": "o2"})
    assert (r.status_code, r.json()["error"]) == (409, "PROMO_INCOMPATIBLE_WITH_DISCOUNT")
    assert usage(client, "SOLO20") == 0


@pytest.mark.parametrize("payload, status, error", [
    ({"code": "NOPE", "userId": "u1", "orderId": "o1"}, 404, "PROMO_NOT_FOUND"),
    ({"code": "OLD", "userId": "u1", "orderId": "o1"}, 422, "PROMO_NOT_ACTIVE"),
    ({"code": "FIX500", "userId": "u1", "orderId": "missing"}, 404, "ORDER_NOT_FOUND"),
])
def test_a4_business_errors_have_status_and_code(env, payload, status, error):
    client, _ = env
    r = client.post(URL, json=payload)
    assert (r.status_code, r.json()["error"]) == (status, error)
    assert r.json()["message"]


def test_a5_pricing_unavailable_is_503_and_counter_unchanged(env):
    client, pricing = env
    pricing.down = True
    r = client.post(URL, json={"code": "FIX500", "userId": "u1", "orderId": "o1"})
    assert (r.status_code, r.json()["error"]) == (503, "PRICING_UNAVAILABLE")
    assert usage(client, "FIX500") == 0


@pytest.mark.parametrize("payload", [
    {"userId": "u1", "orderId": "o1"},
    {"code": "", "userId": "u1", "orderId": "o1"},
    {"code": "FIX500", "orderId": "o1"},
    {"code": "FIX500", "userId": "u1"},
])
def test_a6_request_without_required_fields_is_rejected(env, payload):
    client, _ = env
    assert client.post(URL, json=payload).status_code == 422
