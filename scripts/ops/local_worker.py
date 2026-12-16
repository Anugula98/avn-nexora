"""Run the Celery worker on a Windows computer, with the settings from .env and .env.local.

    cd backend
    python ../scripts/ops/local_worker.py

The plain ``celery -A config worker`` stops there: the Windows build of Redis is 5.0, and Celery
needs 6.2. For local tests only; servers run the command from docker-compose.yml.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "scripts" / "ops")]


def main() -> None:
    from config.celery import app
    from django.conf import settings
    from drill_server import allow_old_redis

    if not settings.DEBUG:
        sys.exit("local_worker.py is for local tests: DEBUG is off.")
    os.environ["E2E_REDIS_URL"] = settings.CELERY_BROKER_URL
    allow_old_redis()
    app.worker_main(["worker", "-Q", "celery,analysis", "--pool=solo", "-l", "INFO"])


if __name__ == "__main__":
    main()
