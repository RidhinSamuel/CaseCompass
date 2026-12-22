"""Tester D3: strict xfail tests for confirmed defects (T-D3-1, T-D3-3, T-D3-5). Remove the marker with the fix."""
import re
from pathlib import Path

import pytest

from app.core.config import Settings

pytestmark = pytest.mark.unit

REPO = Path(__file__).resolve().parents[3]
NGINX = (REPO / "frontend" / "nginx.conf").read_text()


@pytest.mark.xfail(strict=True, reason="T-D3-1: Settings.app_name has no alias, is read from APP_NAME, "
                   "and the drift test (which lists settings by alias) cannot see it")
def test_every_settings_field_has_an_alias_so_the_drift_test_sees_it():
    without_alias = [n for n, f in Settings.model_fields.items() if not f.alias]
    assert not without_alias, f"fields invisible to test_env_example.py: {without_alias}"


@pytest.mark.xfail(strict=True, reason="T-D3-3: backend and nginx both send security headers on /api, "
                   "two Referrer-Policy values and two CSPs, and (production) two HSTS")
def test_nginx_api_location_does_not_duplicate_the_backends_security_headers():
    block = re.search(r"location /api/ \{(.*?)\n    \}", NGINX, re.S).group(1)
    for header in ("Content-Security-Policy", "Referrer-Policy", "X-Frame-Options",
                   "X-Content-Type-Options", "Strict-Transport-Security"):
        assert re.search(rf"proxy_hide_header\s+{header}\s*;", block, re.I), header


@pytest.mark.xfail(strict=True, reason="T-D3-5: `GET /assets` redirects to an absolute http:// URL built "
                   "from $scheme, a downgrade behind a TLS-terminating proxy")
def test_nginx_redirects_are_relative():
    assert re.search(r"^\s*absolute_redirect\s+off\s*;", NGINX, re.M)
