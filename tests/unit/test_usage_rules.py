from datetime import datetime, timezone
from decimal import Decimal

import pytest

from promo.domain import DiscountType, PromoCode, PromoError, Reason, Usage, ensure_usage_allowed

pytestmark = pytest.mark.unit

T0 = datetime(2026, 12, 1, tzinfo=timezone.utc)
T1 = datetime(2026, 12, 31, tzinfo=timezone.utc)


def promo(**kw):
    base = dict(code="SALE", discount_type=DiscountType.PERCENT, value=Decimal("10"), valid_from=T0, valid_to=T1)
    base.update(kw)
    return PromoCode(**base)


def reason(p, usage, user="u1", applied=()):
    with pytest.raises(PromoError) as e:
        ensure_usage_allowed(p, usage, user, list(applied))
    return e.value.reason


@pytest.mark.parametrize("used, ok", [(0, True), (2, True), (3, False), (4, False)])
def test_u6_total_limit_boundary(used, ok):
    p = promo(total_limit=3)
    u = Usage(count=used, users=frozenset())
    if ok:
        ensure_usage_allowed(p, u, "u1", [])
    else:
        assert reason(p, u) == Reason.LIMIT_EXHAUSTED


def test_u6_no_total_limit_means_unlimited():
    ensure_usage_allowed(promo(total_limit=None), Usage(count=10_000, users=frozenset()), "u1", [])


def test_u7_once_per_user_rejects_repeated_use_by_same_user():
    p = promo(once_per_user=True)
    u = Usage(count=1, users=frozenset({"u1"}))
    assert reason(p, u, user="u1") == Reason.ALREADY_USED_BY_USER
    ensure_usage_allowed(p, u, "u2", [])  # другой пользователь может


def test_u7_without_once_per_user_same_user_may_reuse():
    ensure_usage_allowed(promo(once_per_user=False), Usage(count=1, users=frozenset({"u1"})), "u1", [])


def test_u8_exclusive_promo_rejected_when_order_already_has_discount():
    p = promo(exclusive=True)
    assert reason(p, Usage(), applied=["BLACKFRIDAY"]) == Reason.INCOMPATIBLE


def test_u8_exclusive_promo_allowed_without_other_discounts():
    ensure_usage_allowed(promo(exclusive=True), Usage(), "u1", [])


def test_u8_compatible_promo_allowed_with_other_discount():
    ensure_usage_allowed(promo(exclusive=False), Usage(), "u1", ["BLACKFRIDAY"])
