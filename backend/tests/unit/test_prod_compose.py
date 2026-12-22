"""CC-103: docker-compose.prod.yml and the nginx TLS config keep their security properties.

These are file-level checks (no Docker needed); the real run is in CI (`prod-compose` job) and in
docs/test-evidence/D9/.
"""
import re
from pathlib import Path

import pytest
import yaml

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[3]
PROD_TEXT = (ROOT / "docker-compose.prod.yml").read_text()
PROD = yaml.safe_load(PROD_TEXT)
DEV = yaml.safe_load((ROOT / "docker-compose.yml").read_text())
TLS = (ROOT / "frontend" / "nginx.tls.conf.template").read_text()
DEV_NGINX = (ROOT / "frontend" / "nginx.conf").read_text()
ENV_PROD = (ROOT / ".env.prod.example").read_text()


def test_only_nginx_publishes_ports():
    published = {n: s["ports"] for n, s in PROD["services"].items() if s.get("ports")}
    assert list(published) == ["frontend"]
    assert {p.split(":")[-1] for p in published["frontend"]} == {"80", "443"}


@pytest.mark.parametrize("name", ["postgres", "redis", "rabbitmq", "backend", "worker", "migrate"])
def test_internal_services_have_no_ports(name):
    assert "ports" not in PROD["services"][name]


def test_backend_runs_in_production_mode_with_https_origin():
    env = PROD["services"]["backend"]["environment"]
    assert env["APP_ENV"] == "production"
    assert env["DEBUG"] == "false"
    assert env["CORS_ORIGINS"].startswith('["https://')
    assert "http://" not in env["CORS_ORIGINS"]


@pytest.mark.parametrize("name", ["JWT_SECRET_KEY", "POSTGRES_PASSWORD", "RABBITMQ_PASSWORD", "DOMAIN"])
def test_required_variables_fail_when_unset(name):
    assert "${" + name + ":?" in PROD_TEXT


def test_no_dev_credentials_or_secrets_in_prod_compose():
    for bad in ("guest", "docker-dev-secret", "POSTGRES_PASSWORD: postgres", "change-me"):
        assert bad not in PROD_TEXT


def test_nginx_terminates_tls_with_modern_protocols_and_acme_path():
    assert "listen 443 ssl" in TLS
    assert "ssl_protocols TLSv1.2 TLSv1.3;" in TLS
    assert "TLSv1 " not in TLS and "TLSv1.1" not in TLS
    assert "/.well-known/acme-challenge/" in TLS
    assert "return 301 https://${DOMAIN}$request_uri;" in TLS  # never the request Host header


def test_hsts_when_nginx_serves_https_and_scheme_is_forwarded():
    assert re.search(r"map \$scheme \$hsts_value\s*{[^}]*https\s+\"max-age=31536000", TLS)
    assert "proxy_set_header X-Forwarded-Proto $scheme;" in TLS
    assert "proxy_set_header X-Forwarded-For $remote_addr;" in TLS  # replace, never append


def test_metrics_stay_internal():
    assert re.search(r"location = /metrics\s*{\s*return 404;", TLS)


def test_tls_config_keeps_the_dev_config_locations_and_limits():
    for needle in ("location /api/", "location = /healthz", "location /assets/",
                   "client_max_body_size 10m", "proxy_read_timeout 180s",
                   "proxy_hide_header Strict-Transport-Security",
                   "include /etc/nginx/snippets/security-headers.conf"):
        assert needle in DEV_NGINX and needle in TLS, needle


def test_dev_compose_is_unchanged_in_spirit():
    assert DEV["services"]["backend"]["environment"]["APP_ENV"] == "development"
    assert "ports" in DEV["services"]["frontend"]


def test_certbot_service_is_optional_and_webroot():
    certbot = PROD["services"]["certbot"]
    assert certbot["profiles"] == ["letsencrypt"]
    assert "--webroot" in " ".join(certbot["entrypoint"])


def test_env_prod_example_lists_every_required_variable():
    for name in ("DOMAIN", "ACME_EMAIL", "JWT_SECRET_KEY", "POSTGRES_PASSWORD", "RABBITMQ_PASSWORD"):
        assert re.search(rf"^{name}=", ENV_PROD, re.M)


def test_ci_validates_the_prod_compose_file():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    assert "docker-compose.prod.yml" in ci and "config -q" in ci
