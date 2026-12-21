"""Production sends plain http to https, except the health checks and /metrics, which containers
and Prometheus call directly over plain http (docker-compose.vps.yml and .staging.yml)."""

import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
PATHS = ("/healthz", "/readyz", "/metrics", "/healthz/x", "/metricsx", "/api/v1/", "/admin/", "/")
READ = (
    "from django.middleware.security import SecurityMiddleware; "
    "from django.test import RequestFactory; "
    "mw = SecurityMiddleware(lambda r: None); rf = RequestFactory(); "
    f"print(*[getattr(mw.process_request(rf.get(p)), 'status_code', 200) for p in {PATHS!r}])"
)


def test_only_health_and_metrics_skip_the_https_redirect():
    env = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.settings.production",
        "DJANGO_SECRET_KEY": "x" * 50,
        "DJANGO_ALLOWED_HOSTS": "testserver",
    }
    env.pop("SECURE_SSL_REDIRECT", None)
    code = f"import django; django.setup(); {READ}"
    out = subprocess.run(  # noqa: S603 - this Python with fixed arguments
        [sys.executable, "-c", code], cwd=BACKEND, env=env, capture_output=True, text=True
    )
    assert out.returncode == 0, out.stderr[-2000:]
    codes = out.stdout.strip().splitlines()[-1].split()
    assert codes == ["200", "200", "200", "301", "301", "301", "301", "301"]
