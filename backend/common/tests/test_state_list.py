"""The shop's state dropdown offers exactly the names the server accepts."""

from __future__ import annotations

import re
from pathlib import Path

from tax.states import GST_STATES

SHOP_LIST = Path(__file__).resolve().parents[3] / "frontend/src/components/address/states.ts"


def test_the_dropdown_matches_the_gst_states() -> None:
    names = re.findall(r'^  "(.+)",$', SHOP_LIST.read_text(encoding="utf-8"), re.MULTILINE)
    assert names == sorted(set(GST_STATES.values()))
