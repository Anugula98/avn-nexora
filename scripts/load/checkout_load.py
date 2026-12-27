"""Load test of cart, checkout and payment against a local demo API. Never point it at a real shop.

    python scripts/load/checkout_load.py shop --users 25 --seconds 45
    python scripts/load/checkout_load.py rush --users 60 --variant 12

``shop``: visitors look at products, fill a cart, check out, and half of them pay.
``rush``: all visitors buy the same variant at once; more orders than pieces is a failure.
Prints JSON. The API runs as checkout_server.py processes on --ports.
"""

from __future__ import annotations

import argparse
import http.client
import json
import random
import threading
import time
import uuid
from collections import Counter, defaultdict

ADDRESS = {
    "recipient_name": "DEMO Load Buyer", "phone": "9876543210", "line1": "10 DEMO Road",
    "line2": "", "city": "Bengaluru", "state": "Karnataka", "pin_code": "560001",
}
lock = threading.Lock()
times: dict[str, list[float]] = defaultdict(list)
problems: Counter[str] = Counter()


class Visitor:
    def __init__(self, port: int) -> None:
        self.port, self.cookies = port, {}

    def call(self, name: str, method: str, path: str, body: dict | None = None):
        headers = {"Content-Type": "application/json", "Host": "localhost",
                   "Cookie": "; ".join(f"{k}={v}" for k, v in self.cookies.items()),
                   "X-CSRFToken": self.cookies.get("csrftoken", "")}
        began = time.perf_counter()
        status, raw = 0, b""
        try:
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
            conn.request(method, "/api/v1" + path, json.dumps(body) if body else None, headers)
            res = conn.getresponse()
            status, raw = res.status, res.read()
            for value in res.headers.get_all("Set-Cookie") or []:
                key, _, rest = value.partition("=")
                self.cookies[key] = rest.split(";")[0]
            conn.close()
        except OSError as exc:
            raw = repr(exc).encode()
        with lock:
            times[name].append(time.perf_counter() - began)
            if not 200 <= status < 300:
                problems[f"{name}: {status} {raw[:110].decode(errors='replace')}"] += 1
        return json.loads(raw) if 200 <= status < 300 and raw else None

    def buy(self, variants: list[int], pay: bool, think=lambda: None) -> bool:
        for variant in variants:
            added = self.call("cart add", "POST", "/cart/items/",
                              {"variant_id": variant, "quantity": 1})
            if added is None:
                return False
            think()
        self.call("cart view", "GET", "/cart/")
        think()
        session = self.call("checkout", "POST", "/checkout/sessions/", {
            "customer_email": f"load-{uuid.uuid4().hex[:10]}@demo.avnnexora.invalid",
            "coupon_code": "", "address": ADDRESS})
        if session is None:
            return False
        think()
        done = self.call("confirm", "POST",
                         f"/checkout/sessions/{session['session_token']}/confirm/",
                         {"acknowledge_changes": False})
        if done is None:  # as a customer who reads the message and presses the button again
            done = self.call("confirm again", "POST",
                             f"/checkout/sessions/{session['session_token']}/confirm/",
                             {"acknowledge_changes": True})
        if done and pay:
            proof = self.call("(fake gateway)", "POST", "/payments/e2e/simulate/", {
                "provider_order_id": done["payment"]["provider_order_id"], "outcome": "success"})
            if proof:
                self.call("pay verify", "POST", "/payments/verify/", proof)
        return done is not None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=["shop", "rush"])
    ap.add_argument("--users", type=int, default=25)
    ap.add_argument("--seconds", type=int, default=45)
    ap.add_argument("--variant", type=int, default=0)
    ap.add_argument("--exclude", type=int, default=0, help="variant kept for the rush")
    ap.add_argument("--lines", type=int, default=3, help="most products in one cart (shop)")
    ap.add_argument("--ports", default="8100,8101,8102")
    args = ap.parse_args()
    ports = [int(p) for p in args.ports.split(",")]

    found = Visitor(ports[0]).call("products", "GET", "/catalog/products/")
    variants = [v["id"] for p in found["results"] for v in p.get("variants", [])
                if v["id"] != args.exclude]
    for port in ports:  # open connections and fill caches before measuring
        for _ in range(8):
            Visitor(port).call("warm", "GET", "/catalog/products/")
    times.clear()
    problems.clear()
    end = time.monotonic() + args.seconds
    bought: Counter[str] = Counter()
    gate = threading.Barrier(args.users)

    def shop(n: int) -> None:
        def think() -> None:
            time.sleep(random.uniform(1, 3))
        time.sleep(random.uniform(0, 3))
        while time.monotonic() < end:
            visitor = Visitor(random.choice(ports))
            visitor.call("products", "GET", "/catalog/products/")
            think()
            chosen = random.sample(variants, min(len(variants), random.randint(1, args.lines)))
            result = visitor.buy(chosen, random.random() < 0.5, think)
            with lock:
                bought["orders" if result else "no order"] += 1
            think()

    def rush(n: int) -> None:
        visitor = Visitor(ports[n % len(ports)])
        gate.wait()
        result = visitor.buy([args.variant], pay=True)
        with lock:
            bought["orders" if result else "no order"] += 1

    began = time.monotonic()
    workers = [threading.Thread(target=shop if args.mode == "shop" else rush, args=(n,))
               for n in range(args.users)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    total = time.monotonic() - began

    def rank(values: list[float], share: float) -> int:
        return round(sorted(values)[min(len(values) - 1, int(len(values) * share))] * 1000)

    calls = sum(map(len, times.values()))
    print(json.dumps({
        "mode": args.mode, "users": args.users, "seconds": round(total, 1), "requests": calls,
        "per_second": round(calls / total, 1), "bought": dict(bought),
        "failed": sum(problems.values()), "problems": dict(problems.most_common(8)),
        "ms": {k: {"n": len(v), "p50": rank(v, 0.5), "p95": rank(v, 0.95), "max": rank(v, 1)}
               for k, v in times.items()},
    }, indent=1))


if __name__ == "__main__":
    main()
