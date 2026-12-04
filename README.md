# Сервис применения промокодов

ИТМО · Тестирование ПО · ПР6 · индивидуальный вариант 2 · Дьяконов Александр Владимирович (группа 2).

Сервис решает, можно ли применить промокод к заказу, и считает скидку. Текущую стоимость заказа и уже применённые
скидки он получает от внешнего Pricing Service. Реализован по TDD: каждый шаг — пара коммитов `test(red)` → `feat(green)`,
иногда с `refactor`.

## Установка и запуск

Нужен Python 3.12.

```bash
python -m venv .venv
.venv/Scripts/activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

python -m pytest                # все 65 тестов
python -m pytest -m unit        # 32 unit
python -m pytest -m api         # 11 API
python -m pytest -m contract    # 17 contract
python -m pytest -m system      # 5 system
```

Запуск сервиса (Pricing Service должен отвечать по адресу из `PRICING_URL`):

```bash
PRICING_URL=http://localhost:8081 PROMOS_FILE=data/promos.example.json uvicorn promo.main:app --port 8000
```

## API

`POST /api/v1/promocodes/apply`

```json
{"code": "WINTER10", "userId": "u1", "orderId": "o-1001"}
```

Успех — `200`:

```json
{"orderId": "o-1001", "code": "WINTER10", "originalAmount": "2499.90", "discount": "249.99", "finalAmount": "2249.91"}
```

Ошибки — `{"error": "<код>", "message": "<текст>"}`:

| Код | HTTP | Когда |
| --- | --- | --- |
| `PROMO_NOT_FOUND` | 404 | Промокода нет |
| `PROMO_NOT_ACTIVE` | 422 | Вне периода действия (границы включительно) |
| `ORDER_BELOW_MIN_AMOUNT` | 422 | Текущая стоимость меньше минимальной суммы |
| `PROMO_LIMIT_EXHAUSTED` | 409 | Общий лимит использований исчерпан |
| `PROMO_ALREADY_USED_BY_USER` | 409 | Ограничение «один раз на пользователя» |
| `PROMO_INCOMPATIBLE_WITH_DISCOUNT` | 409 | Промокод несовместим, а к заказу уже применена скидка |
| `ORDER_NOT_FOUND` | 404 | Pricing Service ответил 404 |
| `PRICING_UNAVAILABLE` | 503 | Pricing Service ответил 5xx или не ответил вовремя |
| `PRICING_CONTRACT_VIOLATION` | 502 | Ответ Pricing Service нарушает контракт |
| — | 422 | В запросе нет `code`, `userId` или `orderId` |

`GET /api/v1/promocodes/{code}/usage` — `{"code": "...", "usedCount": N}`, счётчик успешных применений.

## Правила расчёта

- Процентная скидка считается от текущей стоимости и округляется до копейки, половина — вверх.
- Фиксированная скидка вычитается из текущей стоимости; скидка не больше стоимости, итог не меньше нуля.
- Счётчик и список пользователей меняются только при успешном применении. Проверка лимита и запись использования
  выполняются под блокировкой промокода, поэтому параллельные запросы не превышают лимит.
- Порядок проверок: промокод существует → заказ получен → период → минимальная сумма → лимит → «один раз» → совместимость.

## Границы тестов

| Уровень | Что настоящее | Что заменено | Файлы |
| --- | --- | --- | --- |
| Unit | Функции расчёта и правила домена, сервис с хранилищем в памяти | Pricing Service — объект-подделка, часы фиксированы | `tests/unit/` |
| API | Приложение FastAPI, валидация, сервис, хранилище | Pricing Service — подделка в памяти; запросы через `TestClient` без сети | `tests/api/` |
| Contract | `PricingClient`, разбор и проверка ответа | HTTP-транспорт `httpx.MockTransport`, ответы из файла контракта | `tests/contract/` |
| System | Собранное приложение на uvicorn, настоящие HTTP-запросы, хранилище, конфигурация из JSON | Pricing Service — HTTP-заглушка, раздающая эталон из контракта | `tests/system/` |

Контракт с Pricing Service: [`contracts/pricing-service.order-pricing.json`](contracts/pricing-service.order-pricing.json).
Один и тот же файл используют contract-тесты потребителя и заглушка в системных тестах.

## Pull requests

| PR | Ветка | Что вошло |
| --- | --- | --- |
| [#1](https://github.com/AlexDyakonov/itmo-testing-pr6-promocodes/pull/1) | `feature/discount-calculation` | Расчёт процентной и фиксированной скидки, период действия, минимальная сумма |
| [#2](https://github.com/AlexDyakonov/itmo-testing-pr6-promocodes/pull/2) | `feature/usage-limits` | Общий лимит, «один раз на пользователя», несовместимость, сервис и хранилище |
| [#3](https://github.com/AlexDyakonov/itmo-testing-pr6-promocodes/pull/3) | `feature/pricing-contract-and-api` | Контракт и клиент Pricing Service, HTTP API, системные тесты, README, CI |

## TDD-коммиты

| Шаг | Red | Green | Refactor |
| --- | --- | --- | --- |
| Процентная скидка | `845af3f` | `ab218b7` | — |
| Фиксированная скидка, итог ≥ 0 | `43c4ac5` | `2243eec` | `a4d12eb` |
| Период и минимальная сумма | `d733dcf` | `66a513d` | — |
| Лимит, один раз, несовместимость | `da4f837` | `bcdc5cc` | — |
| Сервис и счётчик | `6b48598` | `b0e9464` | — |
| Контракт Pricing Service | `8128caf` | `443b326` | — |
| HTTP API | `6fff147` | `9897951` | — |
| Системные сценарии | `fcaf0e9` | `e579330` | `c562879` |

Хеш итогового коммита указан в отчёте.
