from concurrent.futures import ThreadPoolExecutor

import pytest

pytestmark = pytest.mark.system
URL = "/api/v1/promocodes/apply"


def used(client, code):
    return client.get(f"/api/v1/promocodes/{code}/usage").json()["usedCount"]


def test_sys1_full_flow_through_real_http(system):
    client, stub = system
    stub.add_order("o-1", "1500.00")
    r = client.post(URL, json={"code": "WINTER10", "userId": "u1", "orderId": "o-1"})
    assert r.status_code == 200
    assert r.json() == {"orderId": "o-1", "code": "WINTER10", "originalAmount": "1500.00",
                        "discount": "150.00", "finalAmount": "1350.00"}
    assert stub.requests == ["/api/v1/orders/o-1/pricing"]
    assert used(client, "WINTER10") == 1


def test_sys2_reference_contract_order_with_existing_discount(system):
    client, _ = system
    r = client.post(URL, json={"code": "SOLO20", "userId": "u1", "orderId": "o-1001"})
    assert (r.status_code, r.json()["error"]) == (409, "PROMO_INCOMPATIBLE_WITH_DISCOUNT")
    r = client.post(URL, json={"code": "WINTER10", "userId": "u1", "orderId": "o-1001"})
    assert r.status_code == 200
    assert (r.json()["discount"], r.json()["finalAmount"]) == ("249.99", "2249.91")
    assert (used(client, "SOLO20"), used(client, "WINTER10")) == (0, 1)


def test_sys3_pricing_outage_does_not_change_counter_and_retry_succeeds(system):
    client, stub = system
    stub.add_order("o-2", "1000.00")
    stub.status = 503
    r = client.post(URL, json={"code": "ONCE300", "userId": "u1", "orderId": "o-2"})
    assert (r.status_code, r.json()["error"]) == (503, "PRICING_UNAVAILABLE")
    assert used(client, "ONCE300") == 0
    stub.status = 200
    r = client.post(URL, json={"code": "ONCE300", "userId": "u1", "orderId": "o-2"})
    assert (r.status_code, r.json()["finalAmount"]) == (200, "700.00")
    assert used(client, "ONCE300") == 1


def test_sys4_once_per_user_across_orders(system):
    client, stub = system
    stub.add_order("o-3", "1000.00")
    stub.add_order("o-4", "2000.00")
    assert client.post(URL, json={"code": "ONCE300", "userId": "u7", "orderId": "o-3"}).status_code == 200
    r = client.post(URL, json={"code": "ONCE300", "userId": "u7", "orderId": "o-4"})
    assert (r.status_code, r.json()["error"]) == (409, "PROMO_ALREADY_USED_BY_USER")
    assert client.post(URL, json={"code": "ONCE300", "userId": "u8", "orderId": "o-4"}).status_code == 200
    assert used(client, "ONCE300") == 2


def test_sys5_total_limit_holds_under_concurrent_requests(system):
    client, stub = system
    stub.add_order("o-5", "1000.00")

    def attempt(i):
        return client.post(URL, json={"code": "LIMIT5", "userId": f"user-{i}", "orderId": "o-5"})

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(attempt, range(20)))
    statuses = sorted(r.status_code for r in results)
    assert statuses.count(200) == 5
    assert statuses.count(409) == 15
    assert {r.json()["error"] for r in results if r.status_code == 409} == {"PROMO_LIMIT_EXHAUSTED"}
    assert used(client, "LIMIT5") == 5
