"""CC-126: cheap repository hygiene checks that run on every push without extra tools.

The full scan (gitleaks over history and tree) is the `secret-scan` job in `ci.yml`; its
configuration and reviewed false positives are in `.gitleaks.toml`.
"""
import re
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.security

ROOT = Path(__file__).resolve().parents[3]

# `.env`, `prod.env`, `.env.local` and the like (the caller then allows `.env.example`).
ENV_NAME = re.compile(r"(^|/)(\.env|[^/]+\.env|\.env\.[^/]+)$")

PATTERNS = {
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----"),
    "AWS access key id": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "Google API key": re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[0-9A-Za-z]{36,}\b"),
    "Slack token": re.compile(r"\bxox[abprs]-[0-9A-Za-z\-]{10,}\b"),
    "OpenAI-style key": re.compile(r"\bsk-[A-Za-z0-9]{32,}\b"),
}


def _tracked() -> list[str]:
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True,
                             check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout")
    return [line for line in out.splitlines() if line]


def test_no_env_file_is_tracked():
    bad = [f for f in _tracked() if ENV_NAME.search(f) and not f.endswith(".env.example")]
    assert bad == []


@pytest.mark.parametrize("name,expected", [
    (".env", True), ("backend/.env", True), ("prod.env", True), ("a/b/staging.env", True),
    (".env.local", True), (".env.example", True), ("env.py", False), ("docs/environment.md", False),
    ("backend/app/core/env_utils.py", False),
])
def test_env_name_pattern(name, expected):
    assert bool(ENV_NAME.search(name)) is expected


def test_env_example_has_no_real_secret_values():
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    for line in text.splitlines():
        m = re.match(r"\s*(GEMINI_API_KEY|JWT_SECRET_KEY)\s*=\s*(\S+)", line)
        if m:
            pytest.fail(f"{m.group(1)} has a value in .env.example: leave it empty")


@pytest.mark.parametrize("label", sorted(PATTERNS))
def test_tracked_files_hold_no_known_secret_format(label):
    hits = []
    for rel in _tracked():
        path = ROOT / rel
        if path.suffix in {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".ico", ".woff", ".woff2",
                           ".lock", ".sig"} or not path.is_file():
            continue
        try:
            body = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if PATTERNS[label].search(body):
            hits.append(rel)
    assert hits == [], f"{label} pattern found in: {hits}"


def test_the_scanner_patterns_catch_planted_secrets():
    """Guards the guard: each pattern really matches a sample of its own format."""
    samples = {
        "private key": "-----BEGIN RSA " + "PRIVATE KEY-----",
        "AWS access key id": "AKIA" + "ABCDEFGHIJKLMNOP",
        "Google API key": "AIza" + "A" * 35,
        "GitHub token": "ghp_" + "a" * 36,
        "Slack token": "xoxb-" + "1" * 12,
        "OpenAI-style key": "sk-" + "a" * 40,
    }
    assert set(samples) == set(PATTERNS)
    for label, sample in samples.items():
        assert PATTERNS[label].search(sample), label
