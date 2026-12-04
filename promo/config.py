import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from promo.domain import DiscountType, PromoCode


def load_promos(path: Path) -> list[PromoCode]:
    """Загрузить промокоды из JSON-файла (формат — data/promos.example.json)."""
    items = json.loads(Path(path).read_text(encoding="utf-8"))
    return [
        PromoCode(
            code=i["code"],
            discount_type=DiscountType(i["type"]),
            value=Decimal(i["value"]),
            valid_from=datetime.fromisoformat(i["validFrom"]),
            valid_to=datetime.fromisoformat(i["validTo"]),
            min_order_amount=Decimal(i.get("minOrderAmount", "0")),
            total_limit=i.get("totalLimit"),
            once_per_user=i.get("oncePerUser", False),
            exclusive=i.get("exclusive", False),
        )
        for i in items
    ]
