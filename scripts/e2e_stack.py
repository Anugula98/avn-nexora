"""Start the complete end-to-end stack with one command.

    python scripts/e2e_stack.py            # fresh DB, migrate, seed, build, run
    python scripts/e2e_stack.py --reuse    # keep the existing e2e database
    python scripts/e2e_stack.py --reuse --skip-build   # also keep the last frontend build

Runs, in the foreground until Ctrl+C (or until Playwright stops it):
  * Django backend on http://127.0.0.1:8000 with config.settings.e2e
    (fake payment and shipping providers; real provider keys are removed),
  * a Celery worker for the default and analysis queues,
  * the production Next.js build on http://localhost:3000, which proxies /api/v1 to the backend.

PostgreSQL and Redis must already be reachable (POSTGRES_* and E2E_REDIS_URL, defaults
localhost). In CI they are service containers. Uploaded files use local file storage under
backend/private_storage; Cloudinary is disabled. All data is DEMO data in the disposable
database avn_nexora_e2e (E2E_POSTGRES_DB).
"""

from __future__ import annotations

import argparse
import contextlib
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
# E2E_BACKEND_PORT: another port when something else uses 8000 (then the shop must be rebuilt).
BACKEND_PORT = int(os.environ.get("E2E_BACKEND_PORT", "8000"))
BACKEND_URL = f"http://127.0.0.1:{BACKEND_PORT}"
FRONTEND_URL = "http://localhost:3000"
WINDOWS = os.name == "nt"


def log(msg: str) -> None:
    print(f"[e2e-stack] {msg}", flush=True)


def base_env() -> dict[str, str]:
    env = dict(os.environ)
    env["DJANGO_SETTINGS_MODULE"] = "config.settings.e2e"
    env.setdefault("E2E_POSTGRES_DB", "avn_nexora_e2e")
    env.setdefault("E2E_REDIS_URL", "redis://localhost:6379/5")
    env["PYTHONUNBUFFERED"] = "1"
    env["NEXT_TELEMETRY_DISABLED"] = "1"
    env["INTERNAL_API_URL"] = f"{BACKEND_URL}/api/v1"
    env["NEXT_PUBLIC_API_URL"] = f"{FRONTEND_URL}/api/v1"
    env["NEXT_PUBLIC_SITE_URL"] = FRONTEND_URL
    env["PUBLIC_API_ORIGIN"] = BACKEND_URL  # 3D files go straight to the API, as on Render
    return env


def require_port(host: str, port: int, what: str) -> None:
    try:
        with socket.create_connection((host, port), timeout=3):
            return
    except OSError:
        sys.exit(f"[e2e-stack] {what} is not reachable at {host}:{port}. Start it first.")


def redis_version(host: str, port: int) -> tuple[int, ...]:
    with socket.create_connection((host, port), timeout=3) as s:
        s.sendall(b"INFO server\r\n")
        data = b""
        while b"redis_version:" not in data or not data.endswith(b"\r\n"):
            chunk = s.recv(4096)
            if not chunk:
                break
            data += chunk
    for line in data.decode(errors="replace").splitlines():
        if line.startswith("redis_version:"):
            return tuple(int(x) for x in line.split(":", 1)[1].split(".")[:2])
    return (0,)


def port_free(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def run(cmd: list[str], cwd: Path, env: dict[str, str]) -> None:
    log("$ " + " ".join(cmd))
    subprocess.run(cmd, cwd=cwd, env=env, check=True)


def recreate_database(env: dict[str, str]) -> None:
    import psycopg

    name = env["E2E_POSTGRES_DB"]
    if not name.replace("_", "").isalnum() or "e2e" not in name:
        sys.exit(f"[e2e-stack] refusing to recreate database {name!r}: name must contain 'e2e'.")
    conn = psycopg.connect(
        dbname="postgres",
        user=env.get("POSTGRES_USER", "postgres"),
        password=env.get("POSTGRES_PASSWORD", "postgres"),
        host=env.get("POSTGRES_HOST", "localhost"),
        port=env.get("POSTGRES_PORT", "5432"),
        autocommit=True,
    )
    with conn:
        conn.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        conn.execute(f'CREATE DATABASE "{name}"')
    log(f"database {name} recreated")


def npm() -> str:
    return "npm.cmd" if WINDOWS else "npm"


def wait_for(url: str, what: str, procs: list[subprocess.Popen], timeout: float = 180) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for p in procs:
            if p.poll() is not None:
                sys.exit(f"[e2e-stack] a process exited early (code {p.returncode}) before {what} was up.")
        try:
            with urllib.request.urlopen(url, timeout=5) as resp:  # noqa: S310 - local URL
                if resp.status < 500:
                    log(f"{what} is up ({url})")
                    return
        except Exception:  # noqa: BLE001 - keep polling until ready
            pass
        time.sleep(1)
    sys.exit(f"[e2e-stack] {what} did not come up within {timeout:.0f}s ({url}).")


def stop(procs: list[subprocess.Popen]) -> None:
    for p in procs:
        if p.poll() is None:
            if WINDOWS:
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
            else:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(p.pid, signal.SIGTERM)
    # One shared deadline, well inside the 60 s Playwright allows (playwright.config.ts,
    # gracefulShutdown) before it SIGKILLs this script and the cleanup with it.
    deadline = time.monotonic() + 25
    for p in procs:
        try:
            p.wait(timeout=max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            # Kill the whole group: p.kill() alone would leave the children (gunicorn workers,
            # next-server under npm) running and holding the caller's output pipe open.
            if WINDOWS:
                p.kill()
            else:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(p.pid, signal.SIGKILL)
            p.wait()


def main() -> None:
    # Playwright's webServer and CI stop the stack with SIGTERM. Exit through `finally` so the
    # child process groups (Django, the worker, Next.js) are stopped as well.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reuse", action="store_true", help="keep the existing e2e database")
    parser.add_argument("--skip-build", action="store_true", help="serve the last frontend build")
    parser.add_argument(
        "--eager-tasks",
        action="store_true",
        help="run Celery tasks in-process instead of starting a worker (for Redis older than 6.2)",
    )
    args = parser.parse_args()

    env = base_env()
    require_port(env.get("POSTGRES_HOST", "localhost"), int(env.get("POSTGRES_PORT", "5432")), "PostgreSQL")
    redis = urlparse(env["E2E_REDIS_URL"])
    require_port(redis.hostname or "localhost", redis.port or 6379, "Redis")
    if args.eager_tasks:
        env["E2E_CELERY_EAGER"] = "1"
        log("Celery tasks run in-process (--eager-tasks); no worker is started")
    else:
        version = redis_version(redis.hostname or "localhost", redis.port or 6379)
        if version < (6, 2):
            sys.exit(
                f"[e2e-stack] Redis {'.'.join(map(str, version))} is too old for the Celery worker "
                "(kombu needs 6.2+). Use Redis 7, or pass --eager-tasks."
            )
    for port in (BACKEND_PORT, 3000):
        if not port_free(port):
            sys.exit(f"[e2e-stack] port {port} is already in use; stop whatever is running there.")

    py = sys.executable
    if not args.reuse:
        recreate_database(env)
    # Only this stack's cache keys: the Celery broker uses the same Redis database. Cached rows from
    # the last run would point at a database that is gone.
    run([py, "manage.py", "shell", "-c",
         "from django.core.cache import cache; cache.delete_pattern('*')"], BACKEND, env)
    run([py, "manage.py", "migrate", "--noinput"], BACKEND, env)
    if not args.reuse:
        run([py, "manage.py", "seed_e2e"], BACKEND, {**env, "E2E_SEED": "1"})
    run([py, "manage.py", "collectstatic", "--noinput", "-v", "0"], BACKEND, env)

    popen_kw: dict = {"env": env}
    if WINDOWS:
        popen_kw["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        popen_kw["start_new_session"] = True

    procs: list[subprocess.Popen] = []
    try:
        # Serve Django with gunicorn, as production does (backend/Dockerfile). gunicorn
        # does not run on Windows, where the single-process development server is the fallback and
        # parallel browser runs can overload it.
        gunicorn = shutil.which("gunicorn", path=str(Path(py).parent))
        if gunicorn and not WINDOWS:
            # Threads as well as processes: Next.js server rendering, link prefetches and two
            # browsers need far more than 3 requests at once. Three single-threaded workers made
            # the CI run queue behind slow page renders until it hit the job's time limit.
            server = [gunicorn, "config.wsgi:application", "--bind", f"127.0.0.1:{BACKEND_PORT}",
                      "--workers", "3", "--threads", "8", "--timeout", "120",
                      "--graceful-timeout", "10", "--keep-alive", "10"]
        else:
            log("gunicorn unavailable on this platform: using the Django development server")
            server = [py, "manage.py", "runserver", f"127.0.0.1:{BACKEND_PORT}", "--noreload"]
        procs.append(subprocess.Popen(server, cwd=BACKEND, **popen_kw))
        celery = shutil.which("celery", path=str(Path(py).parent)) or "celery"
        if not args.eager_tasks:
            # A single worker needs no peer handshake or gossip.
            worker = [celery, "-A", "config", "worker", "-Q", "celery,analysis", "--pool=solo",
                      "-l", "WARNING", "--without-mingle", "--without-gossip"]
            procs.append(subprocess.Popen(worker, cwd=BACKEND, **popen_kw))
        wait_for(f"{BACKEND_URL}/healthz", "backend", procs)
        # Build only once Django answers: static pages (the CMS home page) are pre-rendered at build
        # time, and a build without the backend bakes in the fallback until ISR revalidates.
        if not args.skip_build or not (FRONTEND / ".next" / "BUILD_ID").exists():
            run([npm(), "run", "build"], FRONTEND, env)
        procs.append(subprocess.Popen([npm(), "run", "start", "--", "-p", "3000"], cwd=FRONTEND, **popen_kw))
        wait_for(FRONTEND_URL, "frontend", procs)
        log(f"stack ready: {FRONTEND_URL} (Ctrl+C to stop)")
        while all(p.poll() is None for p in procs):
            time.sleep(1)
        sys.exit("[e2e-stack] a process stopped unexpectedly.")
    except KeyboardInterrupt:
        pass
    finally:
        stop(procs)
        log("stopped")


if __name__ == "__main__":
    main()
