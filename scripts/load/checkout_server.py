"""One API process with 4 threads, like one gunicorn worker in production (gunicorn does not run
on Windows). Started by checkout_load.py."""

import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "scripts/ops"), str(ROOT / "scripts/load")]
os.environ["DJANGO_SETTINGS_MODULE"] = "checkout_settings"


class Handler(WSGIRequestHandler):
    def log_message(self, *args) -> None:
        pass

    def address_string(self) -> str:
        return self.client_address[0]  # no reverse DNS


class PoolServer(WSGIServer):
    request_queue_size = 256
    pool = ThreadPoolExecutor(4)

    def _work(self, request, address) -> None:
        try:
            self.finish_request(request, address)
        except Exception:  # noqa: BLE001
            self.handle_error(request, address)
        finally:
            self.shutdown_request(request)

    def process_request(self, request, address) -> None:
        self.pool.submit(self._work, request, address)


if __name__ == "__main__":
    import django

    django.setup()
    from django.core.wsgi import get_wsgi_application

    server = PoolServer(("127.0.0.1", int(sys.argv[1])), Handler)
    server.set_app(get_wsgi_application())
    server.serve_forever()
