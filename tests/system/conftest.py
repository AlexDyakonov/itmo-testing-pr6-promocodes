import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest
import uvicorn

from promo.main import build_app

ROOT = Path(__file__).parents[2]
CONTRACT = json.loads((ROOT / "contracts" / "pricing-service.order-pricing.json").read_text(encoding="utf-8"))


class PricingStub:
    """Заглушка Pricing Service: настоящий HTTP-сервер, ответы по контракту."""

    def __init__(self):
        ref = CONTRACT["response"]["body"]
        self.orders = {ref["orderId"]: ref}
        self.status = 200
        self.requests = []
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                stub.requests.append(self.path)
                parts = self.path.strip("/").split("/")  # api/v1/orders/{id}/pricing
                order_id = parts[3] if len(parts) == 5 else None
                if stub.status != 200:
                    return self._send(stub.status, {"error": "unavailable"})
                if order_id not in stub.orders:
                    return self._send(404, {"error": "not found"})
                return self._send(200, stub.orders[order_id])

            def _send(self, status, body):
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *a):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def add_order(self, order_id, amount, discounts=()):
        self.orders[order_id] = {"orderId": order_id, "currency": "RUB", "currentAmount": amount,
                                 "appliedDiscounts": [{"code": c, "type": "PERCENT"} for c in discounts]}

    def close(self):
        self.server.shutdown()


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def system(tmp_path):
    stub = PricingStub()
    promos = tmp_path / "promos.json"
    promos.write_text(json.dumps([
        {"code": "WINTER10", "type": "PERCENT", "value": "10", "validFrom": "2026-01-01T00:00:00+00:00",
         "validTo": "2099-12-31T23:59:59+00:00"},
        {"code": "SOLO20", "type": "PERCENT", "value": "20", "validFrom": "2026-01-01T00:00:00+00:00",
         "validTo": "2099-12-31T23:59:59+00:00", "exclusive": True},
        {"code": "ONCE300", "type": "FIXED", "value": "300", "validFrom": "2026-01-01T00:00:00+00:00",
         "validTo": "2099-12-31T23:59:59+00:00", "oncePerUser": True},
        {"code": "LIMIT5", "type": "FIXED", "value": "100", "validFrom": "2026-01-01T00:00:00+00:00",
         "validTo": "2099-12-31T23:59:59+00:00", "totalLimit": 5},
    ]), encoding="utf-8")
    app = build_app(pricing_url=stub.url, promos_file=promos)
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    client = httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=10)
    yield client, stub
    client.close()
    server.should_exit = True
    t.join(timeout=5)
    stub.close()
