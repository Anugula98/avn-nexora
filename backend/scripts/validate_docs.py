"""Check the documentation: links, anchors, diagrams, IDs, file paths, counts and secrets.

Run in `backend`: python scripts/validate_docs.py
Needs only the standard library. Exits with 1 when something is wrong.
Generated pages are compared with the code by the `--check` option of the generators.
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from collections.abc import Iterator
from functools import cache
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
ARCHIVE = DOCS / "archive"
BLOCKERS = DOCS / "PRODUCTION_LAUNCH_BLOCKERS.md"
INDEX = DOCS / "DOCUMENTATION_INDEX.md"
AUDIT = DOCS / "DOCUMENTATION_AUDIT_REPORT.md"  # names the old files on purpose
FROZEN = ARCHIVE / "2026-12-11"  # its links were already broken when it was archived

LINK = re.compile(r"(?<!!)\[(?:[^\[\]]|\[[^\]]*\])*\]\(([^)\s]+)\)")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*$")
CODE_PATH = re.compile(
    r"`((?:[\w.\-\[\]]+/)+[\w.\-\[\]]+\.(?:py|ts|tsx|mjs|js|yml|yaml|toml|json|csv|ps1|css|md))`"
)
DIAGRAMS = ("flowchart", "graph", "sequenceDiagram", "stateDiagram-v2", "erDiagram", "journey")
PLACEHOLDER = re.compile(r"\b(TODO|TBD|FIXME|lorem ipsum|coming soon)\b", re.IGNORECASE)
SECRETS = {
    "Razorpay key": re.compile(r"rzp_(?:live|test)_[A-Za-z0-9]{8,}"),
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "AWS key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "Cloudinary address": re.compile(r"cloudinary://\d{6,}:"),
    "Indian mobile number": re.compile(r"(?<![\d.-])(?:\+91[ -]?)?[6-9]\d{4}[ -]?\d{5}(?![\d.-])"),
    "email address": re.compile(
        r"\b[\w.+-]+@(?!example\.|demo\.|2x\b)[\w-]+\.(?:com|in|net|org|co)\b"
    ),
}
ALLOWED_MAIL = re.compile(
    r"@(?:avnnexora\.(?:in|com)|example\.com|company\.com)$|^git@github\.com$"
)
# Where each kind of ID is defined, and what a definition looks like.
DEFINED = {
    "BR": ("01-business/BRD.md", r"^\| (BR-\d{3}) \|"),
    "FR": ("02-product/FUNCTIONAL_REQUIREMENTS.md", r"^\| (FR-\d{3}) \|"),
    "NFR": ("02-product/NON_FUNCTIONAL_REQUIREMENTS.md", r"^\| (NFR-\d{3}) \|"),
    "US": ("02-product/USER_STORIES.md", r"^\| (US-\d{3}) \|"),
    "UC": ("02-product/USE_CASES.md", r"(?:^\| |^#+ )(UC-\d{3})\b"),
    "PROC": ("05-processes/END_TO_END_PROCESSES.md", r"^## (PROC-\d{3}) "),
    "MOD": ("04-modules/MODULE_CATALOG.md", r"^\|.*?\b(MOD-\d{3})\b"),
    "SEC": ("09-security/SECURITY_REQUIREMENTS.md", r"^\| (SEC-\d{3}) \|"),
    "TC": ("10-testing/TEST_CASES.md", r"^\| (TC-\d{3}) \|"),
    "PROD": ("PRODUCTION_LAUNCH_BLOCKERS.md", r"^### (PROD-\d{3})$"),
}
FIELDS = (
    "Title|Priority|Category|Classification|Description|Business impact|Technical impact|Evidence|"
    "Affected module|Affected file paths|Root cause|Recommended resolution|Dependencies|"
    "Required testing|Acceptance criteria|Responsible role|Status|Resolution notes"
).split("|")
CLASSES = {
    "Confirmed blocker": "Open, confirmed blockers",
    "Potential blocker requiring verification": "Open, potential blockers that need a check",
    "Non-blocking improvement": "Open, non-blocking improvements",
    "Resolved blocker": "Resolved",
}
RESULTS = {"PASS", "FAIL", "NOT VERIFIED", "NOT APPLICABLE"}


def pages() -> list[Path]:
    """Every Markdown file of the project, without those that tools write."""
    return [ROOT / "README.md", *sorted(DOCS.rglob("*.md"))]


def is_live(page: Path) -> bool:
    return ARCHIVE not in page.parents


@cache
def text(page: Path) -> str:
    return page.read_text(encoding="utf-8")


def prose(page: Path) -> Iterator[tuple[int, str]]:
    """The numbered lines outside code blocks."""
    fenced = False
    for number, line in enumerate(text(page).splitlines(), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced:
            yield number, line


@cache
def anchors(page: Path) -> frozenset[str]:
    """The anchors GitHub makes from the headings of a page."""
    seen: Counter[str] = Counter()
    found = set(re.findall(r'<a id="([^"]+)"', text(page)))
    for _, line in prose(page):
        if match := HEADING.match(line):
            title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", match[2]).replace("`", "")
            slug = re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-")
            found.add(slug if not seen[slug] else f"{slug}-{seen[slug]}")
            seen[slug] += 1
    return frozenset(found)


def check_links(page: Path) -> Iterator[str]:
    for number, line in prose(page):
        for target in LINK.findall(re.sub(r"`[^`]*`", "", line)):
            if re.match(r"[a-z][a-z0-9+.-]*:", target):
                continue
            path, _, anchor = unquote(target).partition("#")
            goal = (page.parent / path).resolve() if path else page
            if not goal.exists():
                yield f"{number}: link to a missing file: {target}"
            elif anchor and goal.suffix == ".md" and anchor not in anchors(goal):
                yield f"{number}: link to a missing heading: {target}"


def check_diagrams(page: Path) -> Iterator[str]:
    for block in re.finditer(r"```mermaid\n(.*?)```", text(page), re.DOTALL):
        start = text(page)[: block.start()].count("\n") + 1
        lines = [line.strip() for line in block[1].splitlines() if line.strip()]
        if not lines or not lines[0].startswith(DIAGRAMS):
            yield f"{start}: diagram without a known type"
            continue
        plain = re.sub(r'"[^"]*"', "", block[1])
        if lines[0] == "erDiagram":
            if any(re.match(r"(?i)(pk|fk|uk)\b", line) for line in lines):
                yield f"{start}: diagram with PK, FK or UK as a column type, which Mermaid refuses"
        else:
            for left, right in (("[", "]"), ("(", ")"), ("{", "}")):
                if plain.count(left) != plain.count(right):
                    yield f"{start}: diagram with an open {left}"
        openers = ("subgraph", "alt ", "loop ", "par ", "opt ")
        opened = sum(line.startswith(openers) for line in lines)
        if opened != lines.count("end"):
            yield f"{start}: diagram with {opened} blocks and {lines.count('end')} ends"


def check_content(page: Path) -> Iterator[str]:
    if text(page).startswith("# Moved:") or "_baseline" in page.parent.name:
        return  # pointers to the new place, and recorded measurements
    if sum(bool(line.strip()) for line in text(page).splitlines()) < 4:
        yield "1: empty page"
    titles = [line for _, line in prose(page) if line.startswith("# ")]
    if len(titles) != 1:
        yield f"1: {len(titles)} titles instead of 1"
    for number, line in prose(page):
        if match := PLACEHOLDER.search(line):
            yield f"{number}: placeholder: {match[0]}"


def check_secrets(page: Path) -> Iterator[str]:
    for number, line in enumerate(text(page).splitlines(), 1):
        for kind, pattern in SECRETS.items():
            for match in pattern.finditer(line):
                if kind != "email address" or not ALLOWED_MAIL.search(match[0]):
                    yield f"{number}: looks like a secret or personal data: {kind}"


def check_paths(page: Path) -> Iterator[str]:
    """File names in code style must exist, seen from the repository, backend, frontend or docs."""
    bases = (
        ROOT,
        ROOT / "backend",
        ROOT / "frontend",
        ROOT / "frontend" / "src",
        DOCS,
        page.parent,
    )
    for number, line in prose(page):
        for name in CODE_PATH.findall(line):
            if not any((base / name).exists() for base in bases):
                yield f"{number}: file does not exist: {name}"


def check_ids(live: list[Path]) -> Iterator[str]:
    known: set[str] = set()
    for kind, (name, pattern) in DEFINED.items():
        found = Counter(re.findall(pattern, text(DOCS / name), re.MULTILINE))
        if not found:
            yield f"docs/{name}: defines no {kind} number"
        if kind not in ("MOD", "UC"):
            yield from (f"docs/{name}: {i} is defined {n} times" for i, n in found.items() if n > 1)
        known |= set(found)
    mentioned = re.compile(rf"\b(?:{'|'.join(DEFINED)})-\d{{3}}\b")
    for page in live:
        for unknown in sorted(set(mentioned.findall(text(page))) - known):
            if page == BLOCKERS and unknown in ("PROD-064", "PROD-069"):
                continue  # named there as never used
            yield f"{page.relative_to(ROOT).as_posix()}: unknown number {unknown}"


def check_blockers() -> Iterator[str]:
    """Each finding has every field, and the summary matches the details."""
    content = text(BLOCKERS)
    where = BLOCKERS.relative_to(ROOT).as_posix()
    summary = dict(re.findall(r"^\| ([^|]+?) \| (\d+) \|$", content, re.MULTILINE))
    counted: Counter[str] = Counter()
    for block in re.split(r"^### (?=PROD-\d{3}$)", content, flags=re.MULTILINE)[1:]:
        number = block[:8]
        rows = dict(re.findall(r"^\| ([^|]+?) \| (.*?) \|$", block, re.MULTILINE))
        yield from (f"{where}: {number} has no '{name}'" for name in FIELDS if name not in rows)
        kind, priority = rows.get("Classification", ""), rows.get("Priority", "")
        if kind not in CLASSES or not re.fullmatch(r"P[0-3]", priority):
            yield f"{where}: {number} has a wrong priority or classification"
            continue
        counted["Findings in total"] += 1
        counted[CLASSES[kind]] += 1
        if (kind == "Resolved blocker") != (rows.get("Status") == "Resolved"):
            yield f"{where}: {number}: status does not fit the classification"
        if kind != "Resolved blocker":
            counted["Open"] += 1
            counted[f"Open {priority}"] += 1
    for name, value in counted.items():
        if summary.get(name) != str(value):
            yield f"{where}: summary says {summary.get(name)} for '{name}', the details {value}"
    checklist = content.split("## Readiness checklist")[1].split("\n## ")[0]
    results = [row.split(" | ")[1] for row in checklist.splitlines() if row.startswith("| ")][2:]
    yield from (f"{where}: unknown checklist result {r}" for r in results if r not in RESULTS)
    share = round(100 * results.count("PASS") / (len(results) - results.count("NOT APPLICABLE")))
    if f"| Readiness | {share}% " not in content:
        yield f"{where}: readiness should be {share}%"
    decision = re.findall(r"^\*\*Recommendation: (NO-GO|CONDITIONAL GO|GO)\*\*", content, re.M)
    if len(decision) != 1:
        yield f"{where}: needs exactly one recommendation"
    elif decision[0] == "GO" and counted["Open P0"] + counted["Open P1"]:
        yield f"{where}: GO is not allowed while P0 or P1 findings are open"


def check_index(all_pages: list[Path]) -> Iterator[str]:
    """Every current page is in the index, and every archived one in the list of its folder."""
    lists = [INDEX, *ARCHIVE.glob("*/README.md"), *DOCS.glob("0*/*CATALOG.md")]
    lists += DOCS.glob("06-database/DATABASE_SCHEMA.md")
    linked = {
        (page.parent / unquote(target).partition("#")[0]).resolve()
        for page in lists
        for target in LINK.findall(text(page))
        if not re.match(r"[a-z]+:|#", target)
    }
    for page in all_pages:
        if page in linked or page in lists:
            continue
        old = ARCHIVE in page.parents
        if old and any(folder in linked for folder in page.parents):
            continue
        place = "archive list" if old else "index"
        yield f"{page.relative_to(ROOT).as_posix()}: not in the {place}"


def main() -> int:
    everything = pages()
    live = [page for page in everything if is_live(page)]
    problems: list[str] = []
    for page in everything:
        checks = [check_secrets]
        if FROZEN not in page.parents:
            checks.append(check_links)
        if is_live(page):
            checks += [check_diagrams, check_content]
            checks += [check_paths] if page != AUDIT else []
        name = page.relative_to(ROOT).as_posix()
        problems += [f"{name}:{found}" for check in checks for found in check(page)]
    problems += [*check_ids(live), *check_blockers(), *check_index(everything)]
    for problem in problems:
        print(problem)
    diagrams = sum(text(page).count("```mermaid") for page in live)
    print(
        f"{len(live)} current and {len(everything) - len(live)} archived pages, "
        f"{diagrams} diagrams, {len(problems)} problems"
    )
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
