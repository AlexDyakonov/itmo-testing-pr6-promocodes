import threading
from contextlib import contextmanager

from promo.domain import PromoCode, Usage


def normalize(code: str) -> str:
    return code.strip().upper()


class InMemoryPromoRepository:
    def __init__(self):
        self._promos: dict[str, PromoCode] = {}
        self._usage: dict[str, Usage] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()

    def add(self, promo: PromoCode) -> None:
        key = normalize(promo.code)
        self._promos[key] = promo
        self._usage.setdefault(key, Usage())
        self._locks.setdefault(key, threading.Lock())

    def get(self, code: str) -> PromoCode | None:
        return self._promos.get(normalize(code))

    def usage(self, code: str) -> Usage:
        return self._usage.get(normalize(code), Usage())

    @contextmanager
    def locked(self, code: str):
        with self._guard:
            lock = self._locks.setdefault(normalize(code), threading.Lock())
        with lock:
            yield

    def record_use(self, code: str, user_id: str) -> None:
        key = normalize(code)
        u = self._usage.get(key, Usage())
        self._usage[key] = Usage(count=u.count + 1, users=u.users | {user_id})
