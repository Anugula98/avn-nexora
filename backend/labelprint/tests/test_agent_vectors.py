"""Keeps print-agent/testdata/vectors.json honest.

The Go agent's tests check against this file. If the server's signed messages or its ZPL
allow-list change, the file goes stale and the Go tests would keep passing against old data. This
test fails first, with the fix: ``python print-agent/e2e/gen_vectors.py`` then ``go test ./...``.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

AGENT = Path(__file__).resolve().parents[3] / "print-agent"


@pytest.mark.skipif(not AGENT.is_dir(), reason="print-agent/ is not part of this checkout")
def test_committed_vectors_match_the_server_code() -> None:
    spec = importlib.util.spec_from_file_location("gen_vectors", AGENT / "e2e" / "gen_vectors.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    committed = json.loads((AGENT / "testdata" / "vectors.json").read_text())
    current = json.loads(json.dumps(module.build_vectors()))
    assert current == committed, (
        "print-agent/testdata/vectors.json is out of date with the server. Run "
        "`python print-agent/e2e/gen_vectors.py` (from backend/), "
        "then `go test ./...` in print-agent."
    )
