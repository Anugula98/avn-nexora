"""A complete shop on one computer whose parts can be stopped one at a time (outage drills).

    python scripts/ops/drill_stack.py up --dump backups/restore_drill.dump [--build]
    python scripts/ops/drill_stack.py stop postgres|redis|payment|worker
    python scripts/ops/drill_stack.py start postgres|redis|payment|worker
    python scripts/ops/drill_stack.py metrics | status | down

It starts its own PostgreSQL (port 55432), Redis (56390), API (8100), worker and shop (3000) in
--dir and never touches services that already run. The data comes from a backup of a demo
database, so `up` is also a restore. frontend/e2e/ops/outage_drill.mjs drives it.

Needs PG_BIN (PostgreSQL's bin folder) and redis-server on PATH or in REDIS_BIN.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
WINDOWS = os.name == "nt"
PG_PORT, REDIS_PORT, API_PORT, WEB_PORT = 55432, 56390, 8100, 3000
DB = "avn_nexora_drill"
TOKEN = "drill-metrics-token"  # noqa: S105 (this computer only)


class Stack:
    def __init__(self, folder: Path) -> None:
        self.dir = folder
        self.state_file = folder / "state.json"
        self.payment_flag = folder / "payment_down"
        self.backend = ROOT / "backend"  # rollback_rehearsal.py runs another version from a copy

    @property
    def pids(self) -> dict[str, int]:
        return json.loads(self.state_file.read_text()) if self.state_file.exists() else {}

    def tool(self, name: str, var: str) -> str:
        found = shutil.which(name, path=os.environ.get(var) or None)
        return found or sys.exit(f"{name} not found: set {var}")

    def env(self) -> dict[str, str]:
        redis = f"redis://127.0.0.1:{REDIS_PORT}/0"
        return {
            **os.environ, "DJANGO_SETTINGS_MODULE": "drill_settings",
            "PYTHONPATH": os.pathsep.join([str(HERE), str(self.backend)]),
            "PYTHONUNBUFFERED": "1", "DRILL_BACKEND": str(self.backend), "POSTGRES_HOST": "127.0.0.1", "POSTGRES_PORT": str(PG_PORT),
            "POSTGRES_USER": "postgres", "POSTGRES_PASSWORD": "unused", "POSTGRES_DB": DB,
            "E2E_REDIS_URL": redis, "DRILL_REDIS_CACHE": "1", "METRICS_TOKEN": TOKEN,
            "DRILL_PAYMENT_DOWN": str(self.payment_flag),
            "DRILL_PRIVATE_ROOT": str(self.dir / "private"), "NEXT_TELEMETRY_DISABLED": "1",
            "INTERNAL_API_URL": f"http://127.0.0.1:{API_PORT}/api/v1",
            "NEXT_PUBLIC_API_URL": f"http://localhost:{WEB_PORT}/api/v1",
            "NEXT_PUBLIC_SITE_URL": f"http://localhost:{WEB_PORT}",
        }

    def spawn(self, name: str, cmd: list[str], cwd: Path) -> None:
        kw: dict = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW}
                    if WINDOWS else {"start_new_session": True})
        with (self.dir / f"{name}.log").open("ab") as log:
            p = subprocess.Popen(cmd, cwd=cwd, env=self.env(), stdin=subprocess.DEVNULL,
                                 stdout=log, stderr=log, **kw)
        self.state_file.write_text(json.dumps({**self.pids, name: p.pid}))

    def kill(self, name: str) -> None:
        pids = self.pids
        pid = pids.pop(name, None)
        if pid is None:
            return
        if WINDOWS:
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
        else:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(pid, 9)
        self.state_file.write_text(json.dumps(pids))

    def pg(self, *args: str) -> None:
        data = self.dir / "pgdata"
        # No pipes: the server would inherit them and keep this script waiting.
        subprocess.run([self.tool("pg_ctl", "PG_BIN"), "-D", str(data), "-w", *args], check=True,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def start(self, what: str) -> None:
        if what == "postgres":
            self.pg("-l", str(self.dir / "postgres.log"), "-o", f"-p {PG_PORT} -h 127.0.0.1", "start")
        elif what == "redis":
            self.spawn("redis", [self.tool("redis-server", "REDIS_BIN"), "--port", str(REDIS_PORT),
                                 "--bind", "127.0.0.1", "--save", "", "--appendonly", "no"], self.dir)
            wait_port(REDIS_PORT)
        elif what == "payment":
            self.payment_flag.unlink(missing_ok=True)
        else:
            cmd = {"api": [sys.executable, str(HERE / "drill_server.py"), "api", str(API_PORT)],
                   "worker": [sys.executable, str(HERE / "drill_server.py"), "worker"],
                   "web": ["npm.cmd" if WINDOWS else "npm", "run", "start", "--", "-p", str(WEB_PORT)]}
            self.spawn(what, cmd[what], ROOT / "frontend" if what == "web" else self.backend)

    def stop(self, what: str) -> None:
        if what == "postgres":
            self.pg("-m", "immediate", "stop")
        elif what == "payment":
            self.payment_flag.touch()
        else:
            self.kill(what)


def wait_port(port: int, timeout: float = 60) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        with socket.socket() as s:
            s.settimeout(1)
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.3)
    sys.exit(f"nothing answers on port {port}; see the logs")


def get(path: str, token: str = "") -> dict:
    req = urllib.request.Request(f"http://127.0.0.1:{API_PORT}{path}")  # noqa: S310 - local
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    began = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=60) as res:  # noqa: S310
            status, body = res.status, res.read().decode()
    except urllib.error.HTTPError as exc:
        status, body = exc.code, exc.read().decode()[:300]
    except OSError as exc:
        status, body = 0, str(exc)
    return {"status": status, "seconds": round(time.monotonic() - began, 1), "body": body}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["up", "down", "stop", "start", "metrics", "status"])
    ap.add_argument("what", nargs="?", choices=["postgres", "redis", "payment", "worker", "api", "web"])
    ap.add_argument("--dir", default=str(Path(tempfile.gettempdir()) / "avn_drill"))
    ap.add_argument("--dump", help="pg_dump -Fc file of a demo database")
    ap.add_argument("--build", action="store_true", help="build the shop for this stack first")
    args = ap.parse_args()
    stack = Stack(Path(args.dir))

    if args.command in ("stop", "start"):
        if not args.what:
            sys.exit("name the part")
        getattr(stack, args.command)(args.what)
    elif args.command == "metrics":
        print(json.dumps(get("/metrics", TOKEN)))
    elif args.command == "status":
        print(json.dumps({p: get(p) for p in ("/healthz", "/readyz")}))
    elif args.command == "down":
        for part in ("web", "worker", "api", "redis"):
            stack.kill(part)
        with contextlib.suppress(subprocess.CalledProcessError):
            stack.pg("-m", "fast", "stop")
        stack.payment_flag.unlink(missing_ok=True)
    else:
        if not args.dump:
            sys.exit("--dump is required")
        for port in (PG_PORT, REDIS_PORT, API_PORT, WEB_PORT):
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    sys.exit(f"port {port} is in use; run `down` or stop whatever uses it")
        shutil.rmtree(stack.dir / "pgdata", ignore_errors=True)
        stack.dir.mkdir(parents=True, exist_ok=True)
        stack.state_file.unlink(missing_ok=True)
        stack.payment_flag.unlink(missing_ok=True)
        subprocess.run([stack.tool("initdb", "PG_BIN"), "-D", str(stack.dir / "pgdata"), "-U", "postgres",
                        "-A", "trust", "-E", "UTF8", "--no-locale"], check=True, stdout=subprocess.DEVNULL)
        stack.start("postgres")
        pg = ["-h", "127.0.0.1", "-p", str(PG_PORT), "-U", "postgres"]
        subprocess.run([stack.tool("createdb", "PG_BIN"), *pg, DB], check=True)
        subprocess.run([stack.tool("pg_restore", "PG_BIN"), *pg, "--no-owner", "--no-privileges",
                        "--exit-on-error", "-d", DB, args.dump], check=True)
        stack.start("redis")
        subprocess.run([sys.executable, "manage.py", "migrate", "--noinput", "-v", "0"],
                       cwd=ROOT / "backend", env=stack.env(), check=True)
        stack.start("api")
        wait_port(API_PORT)
        stack.start("worker")
        if args.build:
            subprocess.run(["npm.cmd" if WINDOWS else "npm", "run", "build"], cwd=ROOT / "frontend",
                           env=stack.env(), check=True)
        stack.start("web")
        wait_port(WEB_PORT)
        print("ready")


if __name__ == "__main__":
    main()
