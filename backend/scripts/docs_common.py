"""Shared helpers for the documentation generators in this folder."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
REPO = BACKEND.parent
DOCS = REPO / "docs"
SOURCE = DOCS / "_source"
IDS_FILE = SOURCE / "ids.json"


def setup_django() -> None:
    sys.path.insert(0, str(BACKEND))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")
    import django

    django.setup()


class Ids:
    """Stable document IDs. A known key keeps its number; a new key gets the next one.

    A number is never reused: keys that no longer exist stay in the file.
    """

    def __init__(self) -> None:
        self.data: dict[str, dict[str, int]] = (
            json.loads(IDS_FILE.read_text(encoding="utf-8")) if IDS_FILE.exists() else {}
        )

    def get(self, prefix: str, key: str) -> str:
        known = self.data.setdefault(prefix, {})
        if key not in known:
            known[key] = max(known.values(), default=0) + 1
        return f"{prefix}-{known[key]:03d}"

    def text(self) -> str:
        return json.dumps(self.data, indent=1, sort_keys=True) + "\n"


def read_notes(name: str) -> dict[str, list[str]]:
    """Lines of "key | value | value" from docs/_source."""
    notes = {}
    for line in (SOURCE / name).read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            key, *values = [part.strip() for part in line.split(" | ")]
            notes[key] = values
    return notes


def cell(text: object) -> str:
    """Text that is safe inside a Markdown table cell."""
    return str(text).replace("|", "\\|").replace("\n", " ").replace("<", "&lt;").strip()


def write_or_check(files: dict[Path, str], script: str) -> None:
    """Write the files, or with --check exit 1 when one is out of date."""
    if "--check" not in sys.argv:
        for path, text in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {len(files)} files")
        return
    stale = [
        path.relative_to(REPO).as_posix()
        for path, text in files.items()
        if not path.exists() or path.read_text(encoding="utf-8") != text
    ]
    if stale:
        print(f"Out of date: run python scripts/{script}\n  " + "\n  ".join(stale))
        sys.exit(1)
    print(f"{len(files)} generated documents are up to date.")
