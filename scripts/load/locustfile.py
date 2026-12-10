"""Short load test for the e2e stack: browsing, search, cart and checkout.

    locust -f scripts/load/locustfile.py --host http://localhost:3000 \
        --headless -u 20 -r 5 -t 2m --csv docs/f3_baseline/load

The figures from a single developer machine only show relative cost and regressions. Real
capacity targets need a staging environment sized like production (see docs/TESTING.md).
Only demo data is touched: buyers use the reserved .invalid domain.
"""

import random
import uuid

from locust import HttpUser, between, task

SEARCH_TERMS = ["pla", "nozzle", "printer", "resin", "scanner", "petg"]


class Shopper(HttpUser):
    wait_time = between(1, 3)

    def on_start(self) -> None:
        products = self.client.get("/api/v1/catalog/products/", name="api: products").json()
        self.products = products["results"]
        self.variants = [v["id"] for p in self.products for v in p.get("variants", [])]
        self.client.get("/api/v1/auth/csrf/", name="api: csrf")
        self.csrf = self.client.cookies.get("csrftoken", "")

    def _post(self, path: str, json: dict, name: str):
        return self.client.post(path, json=json, name=name, headers={"X-CSRFToken": self.csrf})

    @task(6)
    def browse(self) -> None:
        product = random.choice(self.products)
        self.client.get("/", name="page: home")
        self.client.get(f"/categories/{product['category_slug']}", name="page: category")
        self.client.get(f"/products/{product['slug']}", name="page: product")

    @task(3)
    def search(self) -> None:
        term = random.choice(SEARCH_TERMS)
        self.client.get(f"/search?q={term}", name="page: search")
        self.client.get(f"/api/v1/catalog/search/suggestions/?q={term}", name="api: suggestions")

    @task(2)
    def cart(self) -> None:
        self._post("/api/v1/cart/items/", {"variant_id": random.choice(self.variants), "quantity": 1},
                   name="api: add to cart")
        self.client.get("/api/v1/cart/", name="api: cart")

    @task(1)
    def checkout(self) -> None:
        self._post("/api/v1/cart/items/", {"variant_id": random.choice(self.variants), "quantity": 1},
                   name="api: add to cart")
        session = self._post(
            "/api/v1/checkout/sessions/",
            {
                "customer_email": f"e2e-load-{uuid.uuid4().hex[:10]}@demo.avnnexora.invalid",
                "coupon_code": "",
                "address": {
                    "recipient_name": "DEMO Load Buyer",
                    "phone": "9876543210",
                    "line1": "10 DEMO Road",
                    "line2": "",
                    "city": "Bengaluru",
                    "state": "Karnataka",
                    "pin_code": "560001",
                },
            },
            name="api: checkout session",
        )
        if session.ok:
            token = session.json()["session_token"]
            self._post(f"/api/v1/checkout/sessions/{token}/confirm/", {"acknowledge_changes": True},
                       name="api: confirm order")
