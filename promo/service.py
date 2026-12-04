from datetime import datetime, timezone

from promo.domain import PromoError, Quote, Reason, ensure_applicable, ensure_usage_allowed, quote


class PromoService:
    def __init__(self, repo, pricing, clock=lambda: datetime.now(timezone.utc)):
        self.repo = repo
        self.pricing = pricing
        self.clock = clock

    def apply(self, code: str, user_id: str, order_id: str) -> Quote:
        promo = self.repo.get(code)
        if promo is None:
            raise PromoError(Reason.NOT_FOUND, "Промокод не найден")
        order = self.pricing.get_order(order_id)
        with self.repo.locked(code):
            ensure_applicable(promo, order.current_amount, self.clock())
            ensure_usage_allowed(promo, self.repo.usage(code), user_id, order.applied_discounts)
            result = quote(promo, order.current_amount)
            self.repo.record_use(code, user_id)
        return result
