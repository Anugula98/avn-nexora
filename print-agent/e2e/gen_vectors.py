"""Regenerate ../testdata/vectors.json from the Django server's own code.

    cd backend && DJANGO_SETTINGS_MODULE=config.settings.test python ../print-agent/e2e/gen_vectors.py

Run it whenever labelprint/security.py (signed messages) or labels/zpl.py (allow-list) change, then
run `go test ./...` in print-agent: a failure means the agent and the server no longer agree.
"""

import base64
import json
import os
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")
django.setup()

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat  # noqa: E402

from labelprint import security  # noqa: E402
from labels.services import SAMPLE_DATA  # noqa: E402
from labels.starters import STARTERS  # noqa: E402
from labels.zpl import find_disallowed, render_zpl  # noqa: E402



def build_vectors() -> dict:
    """The vectors, computed from the server's current code."""
    b64 = lambda raw: base64.b64encode(raw).decode()  # noqa: E731
    agent_seed, server_seed = bytes(range(32)), bytes(range(100, 132))
    agent_key = Ed25519PrivateKey.from_private_bytes(agent_seed)
    server_key = Ed25519PrivateKey.from_private_bytes(server_seed)


    def public(key: Ed25519PrivateKey) -> str:
        return b64(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))


    req = {"method": "POST", "path": "/api/v1/labelprint/agent/tasks/42/result/?a=1&b=x%20y",
           "timestamp": "1766138400", "nonce": "AbCdEfGhIjKlMnOpQr_-",
           "body": '{"outcome":"printed","error":""}'}
    message = security.request_message(
        req["method"], req["path"], req["timestamp"], req["nonce"], req["body"].encode())
    req.update(message=message.decode(), signature=b64(agent_key.sign(message)))

    zpl = "^XA\n^PW400\n^LL240\n^FO16,12^A0N,23^FB368,1,0,L^FH_^FDHello^FS\n^PQ2,0,1,N\n^XZ\n"
    task = {"task_id": 77, "printer_code": "zebra-1", "windows_queue": "ZDesigner ZD220", "dpi": 203,
            "expires_at": "2030-01-01T00:00:00Z", "zpl": zpl, "zpl_sha256": security.sha256_hex(zpl)}
    msg = security.task_message(
        task_id=77, printer_code="zebra-1", windows_queue="ZDesigner ZD220", dpi=203,
        expires_at=datetime(2030, 1, 1, tzinfo=UTC), zpl_sha256=task["zpl_sha256"])
    task.update(message=msg.decode(), signature=b64(server_key.sign(msg)))

    scripts = []
    for spec in STARTERS:
        for dpi in (203, 300):
            out = render_zpl(layout=spec["layout"], width_mm=Decimal(spec["w"]),
                             height_mm=Decimal(spec["h"]), sheet_config={},
                             items=[(SAMPLE_DATA, 2)], dpi=dpi)
            scripts.append({"name": f"{spec['code']}@{dpi}", "zpl": out.zpl,
                            "expected": find_disallowed(out.zpl)})
    qr = render_zpl(
        layout={"schema_version": 1, "elements": [
            {"id": "q", "type": "qr", "x": 1, "y": 1, "w": 20, "h": 20, "data": "{{w}}"}]},
        width_mm=Decimal(50), height_mm=Decimal(30), sheet_config={},
        items=[({"w": "x^XZ^FO0,0~JR"}, 1)])
    scripts.append({"name": "qr-injection-escaped", "zpl": qr.zpl, "expected": find_disallowed(qr.zpl)})
    cases = {
        "dg": "^XA~DGR:X.GRF,1,1,00^XZ", "jr": "^XA~JR^XZ", "ju": "^XA^JUS^XZ", "sx": "^XA^SXA^XZ",
        "jw": "^XA^JWD^XZ", "df": "^XA^DFX^XZ", "fd_ok": "^XA^A0N,20^FDhi^FS^XZ",
        "ctl": "^XA^FDhi\x01^FS^XZ", "nonascii": "^XA^FDh\u00e9^FS^XZ", "big": "x" * 4_100_000,
        "empty": "", "plain": "hello", "tilde_only": "~", "caret_only": "^", "two": "^XA^SX^SX^XZ",
    }
    for name, script in cases.items():
        entry = {"name": "case-" + name, "zpl": script, "expected": find_disallowed(script)}
        if len(script) > 100_000:  # keep the fixture small: describe it, the test rebuilds it
            entry.update(zpl="", repeat={"char": script[0], "count": len(script)})
        scripts.append(entry)

    return {
        "agent_seed": b64(agent_seed), "agent_public": public(agent_key),
        "server_seed": b64(server_seed), "server_public": public(server_key),
        "request": req, "task": task, "scripts": scripts,
    }


if __name__ == "__main__":
    target = Path(__file__).resolve().parents[1] / "testdata" / "vectors.json"
    target.write_text(json.dumps(build_vectors(), indent=1))
    print(f"wrote {target}")
