"""API server and worker for scripts/ops/drill_stack.py. Demo data only.

    python drill_server.py api 8100
    python drill_server.py worker

``api`` serves Django on threads. While the file named in DRILL_PAYMENT_DOWN exists, the fake
payment provider cannot be reached, like a gateway outage.
"""

import os
import sys
from pathlib import Path

BACKEND = os.environ.get("DRILL_BACKEND", str(Path(__file__).resolve().parents[2] / "backend"))
sys.path.insert(0, BACKEND)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "drill_settings")


def api(port: int) -> None:
    import django

    django.setup()
    allow_old_redis()
    from django.contrib.staticfiles.handlers import StaticFilesHandler
    from django.core.servers.basehttp import run
    from django.core.wsgi import get_wsgi_application

    from integrations.payment import FakePaymentProvider

    flag = Path(os.environ["DRILL_PAYMENT_DOWN"])

    def failing(original):
        def call(*args, **kwargs):
            if flag.exists():
                raise ConnectionError("drill: payment provider unreachable")
            return original(*args, **kwargs)

        return call

    for name in ("create_order", "fetch_payment", "refund", "fetch_refund"):
        setattr(FakePaymentProvider, name, failing(getattr(FakePaymentProvider, name)))
    run("127.0.0.1", port, StaticFilesHandler(get_wsgi_application()), threading=True)


def allow_old_redis() -> None:
    """The Windows build of Redis is 5.0; kombu needs 6.2 for two housekeeping commands."""
    import redis
    from kombu.transport import redis as transport

    version = redis.Redis.from_url(os.environ["E2E_REDIS_URL"]).info("server")["redis_version"]
    if tuple(int(x) for x in version.split(".")[:2]) >= (6, 2):
        return
    # Finds tasks of a crashed worker, after an hour.
    transport.QoS.restore_visible = lambda *args, **kwargs: None
    # "Only move the time forward": with one worker it always does.
    transport.REFRESH_BINDING = transport.REFRESH_BINDING.replace("'GT', ", "")
    print(f"drill: Redis {version}: crashed-worker recovery is off", flush=True)


def worker() -> None:
    from config.celery import app

    allow_old_redis()
    app.worker_main(["worker", "-Q", "celery,analysis", "--pool=solo", "-l", "INFO",
                     "--without-mingle", "--without-gossip"])


if __name__ == "__main__":
    api(int(sys.argv[2])) if sys.argv[1] == "api" else worker()
