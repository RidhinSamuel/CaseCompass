"""Relative links in README.md and docs/**/*.md must resolve (file exists; for a link into a
Markdown file, the #anchor must be one of its headings). The README was split into pages under
docs/ in ticket D12, so a moved section or a renamed heading must not leave a dangling link."""
import re
from pathlib import Path
from urllib.parse import unquote

import pytest

pytestmark = pytest.mark.unit

REPO = Path(__file__).resolve().parents[3]
LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HEADING = re.compile(r"^ {0,3}#{1,6}\s+(.*?)\s*#*\s*$")


def _doc_files() -> list[Path]:
    return [REPO / "README.md", *sorted((REPO / "docs").rglob("*.md"))]


def _lines_outside_fences(text: str):
    fenced = False
    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if not fenced:
            yield line


def github_slug(heading: str) -> str:
    """GitHub's heading anchor: lower-case, drop punctuation except hyphen, spaces to hyphens."""
    text = re.sub(r"[*`]", "", heading)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[^\w\- ]", "", text.strip().lower())
    return text.replace(" ", "-")


def _anchors(path: Path) -> set[str]:
    seen: dict[str, int] = {}
    out = set()
    for line in _lines_outside_fences(path.read_text(encoding="utf-8")):
        m = HEADING.match(line)
        if m:
            s = github_slug(m.group(1))
            n = seen.get(s, 0)
            seen[s] = n + 1
            out.add(s if n == 0 else f"{s}-{n}")
    return out


def broken_links(files: list[Path]) -> list[str]:
    problems = []
    for doc in files:
        text = doc.read_text(encoding="utf-8")
        for line in _lines_outside_fences(text):
            line = re.sub(r"`[^`]*`", "", line)  # code spans are not links
            for target in LINK.findall(line):
                if re.match(r"[a-z][a-z0-9+.-]*:", target, re.I):
                    continue  # http(s), mailto, ...
                path_part, _, frag = target.partition("#")
                dest = doc if not path_part else (doc.parent / unquote(path_part)).resolve()
                rel = doc.relative_to(REPO)
                if not dest.exists():
                    problems.append(f"{rel}: {target} -> missing file")
                elif frag and dest.suffix == ".md" and unquote(frag).lower() not in _anchors(dest):
                    problems.append(f"{rel}: {target} -> no such heading")
    return problems


def test_there_are_pages_to_check():
    names = {p.name for p in _doc_files()}
    assert {"README.md", "architecture.md", "configuration.md", "deployment.md"} <= names


def test_no_broken_relative_links_in_readme_and_docs():
    assert broken_links(_doc_files()) == []


def test_the_checker_catches_a_missing_file_and_a_missing_heading(tmp_path, monkeypatch):
    import sys

    mod = sys.modules[__name__]
    monkeypatch.setattr(mod, "REPO", tmp_path)
    (tmp_path / "a.md").write_text("# Title\n[x](b.md) [y](a.md#nope) [z](a.md#title) [w](https://e.org)\n")
    got = broken_links([tmp_path / "a.md"])
    assert got == ["a.md: b.md -> missing file", "a.md: a.md#nope -> no such heading"]


def test_slug_matches_github_for_the_headings_we_link_to():
    assert github_slug("6.1 Text extraction — `backend/app/services/pdf_extract.py`") == (
        "61-text-extraction--backendappservicespdf_extractpy"
    )
    assert github_slug("Redis (optional): query cache and shared rate limits") == (
        "redis-optional-query-cache-and-shared-rate-limits"
    )
