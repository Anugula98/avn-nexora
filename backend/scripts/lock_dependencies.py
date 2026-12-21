"""Check requirements.lock against the installed packages, or write it from them.

The images and CI install with ``pip install -c requirements.lock``, so every build gets the same
versions (PROD-090). The lock also holds the development tools. CI runs this check, so a package
that is missing in the lock, or has another version, fails the build.

To take newer versions, or after changing pyproject.toml, write it in the same Python as the images
(from the backend folder):

    docker run --rm -v "${PWD}:/app" -w /app python:3.12-slim sh -c \
        "pip install -q '.[dev]' && python scripts/lock_dependencies.py --write"
"""

from __future__ import annotations

import re
import sys
from importlib.metadata import distributions
from pathlib import Path

LOCK = Path(__file__).resolve().parents[1] / "requirements.lock"
HEADER = "# Written by scripts/lock_dependencies.py (Python 3.12, Linux). Do not edit by hand.\n"
NOT_LOCKED = {"pip", "setuptools", "wheel", "avn-nexora-backend"}


def installed() -> dict[str, str]:
    found = {
        re.sub(r"[-_.]+", "-", dist.metadata["Name"]).lower(): dist.version
        for dist in distributions()
    }
    return {name: version for name, version in found.items() if name not in NOT_LOCKED}


def locked() -> dict[str, str]:
    lines = LOCK.read_text(encoding="utf-8").splitlines()
    return dict(line.split("==") for line in lines if line and not line.startswith("#"))


def main() -> int:
    now = installed()
    if "--write" in sys.argv:
        if sys.platform != "linux" or sys.version_info[:2] != (3, 12):
            print("Write the lock file with Python 3.12 on Linux, as in the images.")
            return 1
        rows = "".join(f"{name}=={version}\n" for name, version in sorted(now.items()))
        LOCK.write_text(HEADER + rows, encoding="utf-8")
        return 0
    lock = locked()
    problems = [
        f"{name}: installed {version}, locked {lock.get(name, 'nothing')}"
        for name, version in sorted(now.items())
        if lock.get(name) != version
    ]
    print("\n".join(problems) or f"{len(now)} packages match requirements.lock.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
