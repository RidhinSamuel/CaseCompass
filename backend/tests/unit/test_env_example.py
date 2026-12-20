"""`.env.example` must only list variables the code actually reads."""
import re
from pathlib import Path

import pytest

from app.core.config import Settings

pytestmark = pytest.mark.unit

ENV_EXAMPLE = Path(__file__).resolve().parents[3] / ".env.example"
# Variables read by something other than Settings aliases (e.g. the Dockerfile or scripts).
EXTRA_ALLOWED: set[str] = {"FORWARDED_ALLOW_IPS"}  # read by uvicorn through the Dockerfile CMD


def _listed_vars() -> set[str]:
    names = set()
    for line in ENV_EXAMPLE.read_text().splitlines():
        m = re.match(r"^#?\s*([A-Z][A-Z0-9_]+)=", line)
        if m:
            names.add(m.group(1))
    return names


def test_env_example_has_no_nonexistent_deployment_references():
    text = ENV_EXAMPLE.read_text()
    for stale in ("docker-compose.prod.yml", "Caddy", "WORKER_REPLICAS", "DOMAIN"):
        assert stale not in text


def test_every_env_example_variable_is_a_setting():
    aliases = {f.alias for f in Settings.model_fields.values() if f.alias}
    unknown = _listed_vars() - aliases - EXTRA_ALLOWED
    assert not unknown, f"not read by config.py: {sorted(unknown)}"


def test_every_setting_is_documented_in_env_example():
    aliases = {f.alias for f in Settings.model_fields.values() if f.alias}
    missing = aliases - _listed_vars()
    assert not missing, f"missing from .env.example: {sorted(missing)}"
