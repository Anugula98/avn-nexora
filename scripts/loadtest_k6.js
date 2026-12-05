import { check, sleep } from "k6";
import http from "k6/http";

export const options = {
  stages: [
    { duration: "30s", target: 20 },
    { duration: "1m", target: 50 },
    { duration: "30s", target: 0 },
  ],
  thresholds: {
    http_req_failed: ["rate<0.01"],
    "http_req_duration{flow:browse}": ["p(95)<300"],
    "http_req_duration{flow:search}": ["p(95)<300"],
    "http_req_duration{flow:cart}": ["p(95)<400"],
    "http_req_duration{flow:checkout}": ["p(95)<500"],
  },
};

const BASE = __ENV.API_BASE_URL || "http://localhost/api/v1";

export default function () {
  const catRes = http.get(`${BASE}/catalog/categories/`, { tags: { flow: "browse" } });
  check(catRes, { "categories 200": (r) => r.status === 200 });

  const prodRes = http.get(`${BASE}/catalog/products/`, { tags: { flow: "browse" } });
  check(prodRes, { "products 200": (r) => r.status === 200 });

  const searchRes = http.get(`${BASE}/catalog/products/?q=PLA`, { tags: { flow: "search" } });
  check(searchRes, { "search 200": (r) => r.status === 200 });

  const cartRes = http.get(`${BASE}/cart/`, { tags: { flow: "cart" } });
  check(cartRes, { "cart 200": (r) => r.status === 200 });

  sleep(1);
}
