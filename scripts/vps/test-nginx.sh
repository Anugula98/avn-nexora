#!/usr/bin/env bash
# Tries the production server rules (infrastructure/nginx/vps.conf) with a real nginx, with two small
# stand-ins for Django and the shop behind it. Needs Docker, openssl and curl.
# Two setups: the shop and the backend each at an address of their own, and one address for both.
set -euo pipefail
cd "$(dirname "$0")/../.."

image="$(docker compose config --images nginx 2>/dev/null | grep '^nginx:' | head -1 || true)"
image="${image:-nginx:1.27-alpine}"
name="avn-nginx-test-$$"
tmp="$(mktemp -d)"
cleanup() {
  docker rm -f "$name-stub" "$name-split" "$name-one" > /dev/null 2>&1 || true
  docker network rm "$name" > /dev/null 2>&1 || true
  rm -rf "$tmp"
}
trap cleanup EXIT

mkdir -p "$tmp/letsencrypt/live/shop"
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj "/CN=shop" \
  -keyout "$tmp/letsencrypt/live/shop/privkey.pem" \
  -out "$tmp/letsencrypt/live/shop/fullchain.pem" 2> /dev/null
cat > "$tmp/stub.conf" <<'STUB'
server { listen 8000; location / { default_type text/plain; return 200 "backend host=$http_host proto=$http_x_forwarded_proto ip=$http_x_real_ip uri=$request_uri"; } }
server { listen 3000; location / { default_type text/plain; return 200 "shop host=$http_host proto=$http_x_forwarded_proto uri=$request_uri"; } }
STUB
chmod -R a+rX "$tmp"

docker network create "$name" > /dev/null
docker run -d --name "$name-stub" --network "$name" --network-alias backend --network-alias frontend \
  -v "$tmp/stub.conf:/etc/nginx/conf.d/default.conf:ro" "$image" > /dev/null

start() { # name, https port, http port, shop address, backend address
  docker run -d --name "$name-$1" --network "$name" -p "127.0.0.1:$2:443" -p "127.0.0.1:$3:80" \
    -e NGINX_ENTRYPOINT_LOCAL_RESOLVERS=1 -e NEXT_PUBLIC_SITE_URL="$4" -e PUBLIC_API_ORIGIN="$5" \
    -v "$PWD/infrastructure/nginx/vps.conf:/etc/nginx/templates/default.conf.template:ro" \
    -v "$PWD/infrastructure/nginx/nginx-shop-host.envsh:/docker-entrypoint.d/15-shop-host.envsh:ro" \
    -v "$tmp/letsencrypt:/etc/letsencrypt:ro" "$image" > /dev/null
  for _ in $(seq 30); do
    if curl -sk -m 2 -o /dev/null "https://127.0.0.1:$2/"; then break; fi
    sleep 1
  done
  docker exec "$name-$1" nginx -t || { docker logs "$name-$1"; exit 1; }
}
start split 18443 18080 https://shop.example https://api.shop.example
start one 28443 28080 https://one.example https://one.example

checks=0
failed=0
expect() { # port, host, path, what the answer must match, [http]
  local scheme="${5:-https}" answer
  answer="$(curl -sk -m 5 --resolve "$2:$1:127.0.0.1" -H "Host: $2" \
    -w ' [%{http_code} %{redirect_url}]' "$scheme://$2:$1$3" | tr '\r\n' '  ' || true)"
  checks=$((checks + 1))
  if ! [[ "$answer" =~ $4 ]]; then
    echo "FAIL $scheme $2$3: expected $4, got: $answer"
    failed=$((failed + 1))
  fi
}

# The shop's address
expect 18443 shop.example / '^shop host=shop.example proto=https'
expect 18443 shop.example /products/x '^shop'
expect 18443 shop.example /administrator '^shop'
expect 18443 shop.example /api/v1/cart/ '^backend host=shop.example proto=https ip=[0-9.]+ uri=/api/v1/cart/'
expect 18443 shop.example /media/a.png '^backend'
expect 18443 shop.example /admin '302 https://api.shop.example/admin]'
expect 18443 shop.example '/admin/login/?next=/admin/' '302 https://api.shop.example/admin/login/\?next=/admin/]'
expect 18443 shop.example /oms/ '302 https://api.shop.example/oms/]'
expect 18443 shop.example /cms-admin/pages/ '302 https://api.shop.example/cms-admin/pages/]'
expect 18443 shop.example /admin/labels '^shop host=shop.example'
expect 18443 shop.example /metrics '\[404'
# The backend's address
expect 18443 api.shop.example /admin/ '^backend host=api.shop.example proto=https ip=[0-9.]+'
expect 18443 api.shop.example /oms/ '^backend'
expect 18443 api.shop.example /api/v1/payments/webhook/ '^backend'
expect 18443 api.shop.example /metrics '\[404'
# Any other address, plain http, and the health check of deploy.sh
expect 18443 www.shop.example /shop '301 https://shop.example/shop]'
expect 18443 other.example / '301 https://shop.example/]'
expect 18443 localhost /readyz '^backend host=localhost'
expect 18080 api.shop.example /admin/ '301 https://api.shop.example/admin/]' http
expect 18080 www.shop.example /shop '301 https://shop.example/shop]' http
# One address for both (the rehearsal server)
expect 28443 one.example / '^shop'
expect 28443 one.example /admin/orders/order/ '^backend host=one.example'
expect 28443 one.example /oms/ '^backend'
expect 28443 one.example /api/v1/cart/ '^backend'
expect 28443 other.example / '301 https://one.example/]'

robots() { curl -skI -m 5 --resolve "$1:18443:127.0.0.1" "https://$1:18443/" | grep -ci '^x-robots-tag: noindex' || true; }
checks=$((checks + 1))
if [ "$(robots api.shop.example)" != 1 ] || [ "$(robots shop.example)" != 0 ]; then
  echo "FAIL: search engines must be kept off the backend's address, and only that one"
  failed=$((failed + 1))
fi

echo "nginx rules: $checks checks, $failed failed"
[ "$failed" = 0 ]
