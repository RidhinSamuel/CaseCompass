"""`.env.example` must only list variables the code actually reads."""
import re
from pathlib import Path

import pytest

from app.core.config import Settings

pytestmark = pytest.mark.unit

REPO = Path(__file__).resolve().parents[3]
ENV_EXAMPLE = REPO / ".env.example"
CONFIG_DOC = REPO / "docs" / "configuration.md"
# Variables read by something other than Settings aliases (e.g. the Dockerfile or scripts).
EXTRA_ALLOWED: set[str] = {"FORWARDED_ALLOW_IPS"}  # read by uvicorn through the Dockerfile CMD
# Rows of docs/configuration.md section 13 that are not Settings aliases: the same uvicorn variable, and the
# frontend build argument (read by Vite, not by config.py).
DOC_EXTRA_ALLOWED: set[str] = {"FORWARDED_ALLOW_IPS", "VITE_API_BASE_URL"}


def _setting_names() -> set[str]:
    """Environment name of every Settings field: its alias, else the upper-cased field name
    (pydantic-settings reads an alias-less field from that name), so none is invisible (T-D3-1)."""
    return {f.alias or name.upper() for name, f in Settings.model_fields.items()}


def _listed_vars() -> set[str]:
    names = set()
    for line in ENV_EXAMPLE.read_text().splitlines():
        m = re.match(r"^#?\s*([A-Z][A-Z0-9_]+)=", line)
        if m:
            names.add(m.group(1))
    return names


def test_env_example_has_no_nonexistent_deployment_references():
    text = ENV_EXAMPLE.read_text()
    # The production compose variables (DOMAIN, ...) live in prod.env.example, not here.
    for stale in ("Caddy", "WORKER_REPLICAS", "DOMAIN"):
        assert stale not in text


def test_every_env_example_variable_is_a_setting():
    aliases = _setting_names()
    unknown = _listed_vars() - aliases - EXTRA_ALLOWED
    assert not unknown, f"not read by config.py: {sorted(unknown)}"


def test_every_setting_is_documented_in_env_example():
    aliases = _setting_names()
    missing = aliases - _listed_vars()
    assert not missing, f"missing from .env.example: {sorted(missing)}"


def _readme_section_13_vars() -> set[str]:
    """Every UPPER_CASE name in backticks in the first column of the docs/configuration.md section 13 table."""
    text = CONFIG_DOC.read_text()
    start = text.index("| Variable | Default | Meaning |")
    end = text.index("\n\n", start)
    names: set[str] = set()
    for line in text[start:end].splitlines():
        if not line.startswith("|"):
            continue
        first_cell = line.split("|")[1]
        names.update(re.findall(r"`([A-Z][A-Z0-9_]+)`", first_cell))
    return names


def test_every_setting_is_documented_in_readme_section_13():
    aliases = _setting_names()
    missing = aliases - _readme_section_13_vars()
    assert not missing, f"missing from docs/configuration.md section 13: {sorted(missing)}"


def test_readme_section_13_lists_only_real_settings():
    aliases = _setting_names()
    unknown = _readme_section_13_vars() - aliases - DOC_EXTRA_ALLOWED
    assert not unknown, f"docs/configuration.md section 13 names unknown settings: {sorted(unknown)}"


def test_the_three_lists_agree():
    """config.py, .env.example and docs/configuration.md section 13 name the same settings (drift guard)."""
    aliases = _setting_names()
    assert _listed_vars() - EXTRA_ALLOWED == aliases
    assert _readme_section_13_vars() - DOC_EXTRA_ALLOWED == aliases
