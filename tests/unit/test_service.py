from datetime import datetime, timezone
from decimal import Decimal

import pytest

from promo.domain import DiscountType, PromoCode, PromoError, Reason
from promo.pricing import OrderPricing
from promo.repository import InMemoryPromoRepository
from promo.service import PromoService

pytestmark = pytest.mark.unit

NOW = datetime(2026, 12, 15, tzinfo=timezone.utc)


class FakePricing:
    def __init__(self, *orders):
        self.orders = {o.order_id: o for o in orders}

    def get_order(self, order_id):
        return self.orders[order_id]


def make(promo, *orders):
    repo = InMemoryPromoRepository()
    repo.add(promo)
    return PromoService(repo, FakePricing(*orders), clock=lambda: NOW), repo


def promo(**kw):
    base = dict(code="WINTER10", discount_type=DiscountType.PERCENT, value=Decimal("10"),
                valid_from=datetime(2026, 12, 1, tzinfo=timezone.utc),
                valid_to=datetime(2026, 12, 31, tzinfo=timezone.utc))
    base.update(kw)
    return PromoCode(**base)


ORDER = OrderPricing(order_id="o1", current_amount=Decimal("2000.00"), applied_discounts=[])


def test_s1_success_returns_amounts_and_increments_counter():
    svc, repo = make(promo(), ORDER)
    result = svc.apply("WINTER10", "u1", "o1")
    assert (result.original_amount, result.discount, result.final_amount) == (
        Decimal("2000.00"), Decimal("200.00"), Decimal("1800.00"))
    assert repo.usage("WINTER10").count == 1
    assert "u1" in repo.usage("WINTER10").users


def test_s2_failed_attempt_does_not_increment_counter():
    svc, repo = make(promo(min_order_amount=Decimal("5000")), ORDER)
    with pytest.raises(PromoError) as e:
        svc.apply("WINTER10", "u1", "o1")
    assert e.value.reason == Reason.BELOW_MIN_AMOUNT
    assert repo.usage("WINTER10").count == 0
    assert repo.usage("WINTER10").users == frozenset()


def test_s3_unknown_code_is_rejected():
    svc, _ = make(promo(), ORDER)
    with pytest.raises(PromoError) as e:
        svc.apply("NOPE", "u1", "o1")
    assert e.value.reason == Reason.NOT_FOUND


def test_s4_limit_reached_after_successful_uses():
    svc, repo = make(promo(total_limit=2), ORDER)
    svc.apply("WINTER10", "u1", "o1")
    svc.apply("WINTER10", "u2", "o1")
    with pytest.raises(PromoError) as e:
        svc.apply("WINTER10", "u3", "o1")
    assert e.value.reason == Reason.LIMIT_EXHAUSTED
    assert repo.usage("WINTER10").count == 2


def test_s5_code_lookup_is_case_insensitive_and_trimmed():
    svc, _ = make(promo(), ORDER)
    assert svc.apply("  winter10 ", "u1", "o1").final_amount == Decimal("1800.00")
