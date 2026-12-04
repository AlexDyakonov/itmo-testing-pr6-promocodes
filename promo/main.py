"""Сборка приложения: настоящий PricingClient, хранилище в памяти, промокоды из JSON.

Запуск: PRICING_URL=http://localhost:8081 PROMOS_FILE=data/promos.example.json uvicorn promo.main:app
"""
import os
from pathlib import Path

import httpx

from promo.api import create_app
from promo.config import load_promos
from promo.pricing import PricingClient
from promo.repository import InMemoryPromoRepository
from promo.service import PromoService


def build_app(pricing_url: str, promos_file: Path, timeout: float = 2.0):
    repo = InMemoryPromoRepository()
    for p in load_promos(promos_file):
        repo.add(p)
    pricing = PricingClient(httpx.Client(base_url=pricing_url, timeout=timeout))
    return create_app(PromoService(repo, pricing))


def _from_env():
    return build_app(os.environ.get("PRICING_URL", "http://localhost:8081"),
                     Path(os.environ.get("PROMOS_FILE", "data/promos.example.json")))


def __getattr__(name):  # ленивое создание app для uvicorn promo.main:app
    if name == "app":
        return _from_env()
    raise AttributeError(name)
