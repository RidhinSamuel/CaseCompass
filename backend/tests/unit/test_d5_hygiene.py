"""D5 hygiene guards: no absolute user paths in tracked files (CC-091) and waivers that
are about to expire must be looked at before CI starts failing on them (CC-127)."""
import datetime as dt
import json
import re
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[3]
WARN_DAYS = 14

# A Windows drive path into a user profile (C:/Users/x, C:\Users\x) or a macOS home.
# Case-insensitive for the Windows form; /Users/<name> (macOS) is case-sensitive so that a
# route such as `/api/users/me` is not flagged; /home/<name>/ is a Linux home (`/home/app/`
# is the Docker image's own user and is allowed).
USER_PATH = re.compile(
    r"(?i:[a-z]:[/\\]+users(?:[/\\]|\b))|(?-i:/Users/[A-Za-z0-9_.-]+)"
    r"|(?i:/home/(?!app(?:/|\s|$))[^/\s]+)"
    r"|(?i:[a-z]%3a(?:%5c|%2f)+users)"
    r"|(?i:%USERPROFILE%)|(?i:[a-z]:[/\\]+documents and settings\b)")
# Files that mention such a path on purpose: a filename-sanitiser fixture, the ticket text
# that describes the old problem, and this test.
SKIP_PREFIXES = ("docs/test-evidence/",)  # captured tool output from test runs
ALLOWED = {
    "backend/tests/unit/test_d5_tester.py",
    "backend/tests/security/test_a5_tester.py",
    "backend/tests/unit/test_d5_hygiene.py",
    "backend/tests/unit/test_u1_tester.py",
    "backend/tests/unit/test_r2_tester.py",
    "backend/tests/unit/test_r3_tester.py",
    "backend/tests/unit/test_r4_tester.py",
    "docs/REQUIREMENTS.md",
}


def _tracked_files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True,
                         capture_output=True).stdout
    return [p for p in out.decode().split("\0") if p]


_BINARY_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz", ".woff",
               ".woff2", ".ttf", ".otf", ".eot", ".pyc", ".sqlite", ".db", ".onnx", ".bin")
_BINARY_MAGIC = (b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"%PDF-", b"PK\x03\x04", b"\x1f\x8b",
                 b"wOFF", b"wOF2", b"RIFF", b"\x00\x00\x01\x00")


def decode_text(data: bytes, name: str = "") -> str | None:
    """Text of a tracked file, or None for a truly binary one (known extension or magic number).
    A UTF-8 / UTF-16 BOM is honoured (PowerShell `>` writes UTF-16); UTF-16 without a BOM is
    recognised by its NUL pattern (NULs at the odd or even positions); otherwise UTF-8, then
    latin-1 (decodes any byte string). A file with stray NUL bytes that is not known binary is
    still scanned, with the NULs dropped (T-R3-1)."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig", errors="replace")
    if name.lower().endswith(_BINARY_EXT):
        return None
    if data.startswith(_BINARY_MAGIC) and not (data.startswith(b"%PDF-") and b"\0" not in data):
        return None  # a text file that merely starts with `%PDF-` (no NUL byte) is scanned (T-R4-7 e)
    if b"\0" in data:
        odd, even = data[1::2].count(0), data[0::2].count(0)
        half = max(len(data) // 2, 1)
        if odd > half * 0.3 and odd > 3 * even:
            return data.decode("utf-16-le", errors="replace")
        if even > half * 0.3 and even > 3 * odd:
            return data.decode("utf-16-be", errors="replace")
        return data.decode("latin-1").replace("\0", "")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def user_path_hits(files: list[str], root: Path = ROOT) -> list[str]:
    hits = []
    for rel in files:
        if rel in ALLOWED or rel.startswith(SKIP_PREFIXES):
            continue
        try:
            data = (root / rel).read_bytes()
        except (FileNotFoundError, IsADirectoryError):
            continue  # removed
        text = decode_text(data, rel)
        if text is None:
            continue  # binary
        for n, line in enumerate(text.splitlines(), 1):
            if USER_PATH.search(line):
                hits.append(f"{rel}:{n}")
    return hits


def test_claude_settings_has_no_absolute_user_path():
    text = (ROOT / ".claude" / "settings.json").read_text()
    assert not USER_PATH.search(text)


def test_no_tracked_file_contains_an_absolute_user_path():
    assert user_path_hits(_tracked_files()) == []


def test_user_path_scan_catches_a_planted_path(tmp_path):
    (tmp_path / "x.json").write_text('{"c": "C:/Users/bob/.local/bin/tool.EXE"}')
    (tmp_path / "ok.json").write_text('{"c": "graphify"}')
    assert user_path_hits(["x.json", "ok.json"], tmp_path) == ["x.json:1"]


def waivers_near_expiry(waivers: list[dict], today: dt.date, days: int = WARN_DAYS) -> list[str]:
    limit = today + dt.timedelta(days=days)
    return [f"{w['package']} {w['id']} expires {w['expires']}" for w in waivers
            if dt.date.fromisoformat(w["expires"]) <= limit]


def test_no_audit_waiver_is_within_14_days_of_expiry():
    """Fails 14 days before the earliest waiver expires (now the Pillow one, eval extra only, 2027-01-22) so the
    owner decides (re-triage, extend with a reason, or replace the dependency) before the
    CI audit itself turns red."""
    waivers = json.loads((ROOT / "ci" / "pip_audit_waivers.json").read_text())["waivers"]
    assert waivers_near_expiry(waivers, dt.date.today()) == []


def test_near_expiry_check_flags_a_waiver_inside_the_window():
    w = [{"id": "X-1", "package": "p", "expires": "2027-01-10"},
         {"id": "X-2", "package": "q", "expires": "2027-06-01"}]
    assert waivers_near_expiry(w, dt.date(2026, 12, 28)) == ["p X-1 expires 2027-01-10"]
    assert waivers_near_expiry(w, dt.date(2026, 12, 20)) == []
