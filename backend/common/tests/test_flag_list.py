"""Every flag that the code reads is in the list, and in Django admin (PROD-108)."""

import re
from pathlib import Path

import pytest

from common.flags import DEFAULT_FLAGS
from common.models import FeatureFlag

READS = re.compile(r"""(?:is_enabled|is_flag_enabled|flag_required)\(\s*["'](\w+)["']""")


@pytest.mark.django_db
def test_every_flag_the_code_reads_is_listed_and_seeded():
    backend = Path(__file__).resolve().parents[2]
    used = set()
    for path in backend.glob("*/**/*.py"):
        if not {"tests", "migrations", ".venv", "venv"} & set(path.parts):
            used |= set(READS.findall(path.read_text(encoding="utf-8")))
    assert "sms_notifications" in used
    listed = {name for name, _ in DEFAULT_FLAGS}
    assert used <= listed
    assert listed <= set(FeatureFlag.objects.values_list("name", flat=True))
    assert not FeatureFlag.objects.get(name="show_low_stock_count").enabled
