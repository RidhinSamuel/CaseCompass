"""Tester D9 (CC-103): defects found in docker-compose.prod.yml, the nginx TLS template and the scripts.

File-level checks only (no Docker). Each test states the behaviour the defect row T-D9-n in docs/REQUIREMENTS.md asks for. They were
strict xfails until the developer fixed the defects (batch D9 fixes); the markers are now removed. The measured
reproductions against a real Docker run are in docs/test-evidence/D9-tester/.
"""
import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[3]
PROD = yaml.safe_load((ROOT / "docker-compose.prod.yml").read_text())
TLS = (ROOT / "frontend" / "nginx.tls.conf.template").read_text()
ENV_PROD = (ROOT / "prod.env.example").read_text()
RELOAD = (ROOT / "frontend" / "nginx-reload-loop.sh").read_text()
BOOTSTRAP = ROOT / "scripts" / "tls_bootstrap.sh"


def test_nginx_re_resolves_the_backend_name():
    assert re.search(r"^\s*resolver\s+127\.0\.0\.11", TLS, re.M)


def test_worker_restarts_after_a_host_restart():
    assert PROD["services"]["worker"]["restart"] in ("always", "unless-stopped")


def test_bootstrap_keeps_an_existing_certificate(tmp_path):
    certs = tmp_path / "certs"
    live = certs / "live" / "example.org"
    live.mkdir(parents=True)
    (live / "fullchain.pem").write_text("REALCERT")
    (live / "privkey.pem").write_text("REALKEY")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "docker"
    stub.write_text("#!/bin/sh\nexit 0\n")
    stub.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "DOMAIN": "example.org",
           "ACME_EMAIL": "a@example.org", "CERTS_DIR": str(certs)}
    subprocess.run([str(BOOTSTRAP)], env=env, check=False, capture_output=True)
    assert (live / "fullchain.pem").exists() and (live / "fullchain.pem").read_text() == "REALCERT"


def test_fixed_proxy_address_is_outside_the_dynamic_pool():
    ipam = PROD["networks"]["default"]["ipam"]["config"][0]
    assert "ip_range" in ipam


def test_unknown_hosts_are_rejected_or_host_is_pinned():
    pinned = re.search(r"proxy_set_header\s+Host\s+\$\{DOMAIN\}", TLS)
    rejected = "default_server" in TLS and "ssl_reject_handshake on" in TLS
    assert pinned or rejected


def test_env_example_says_passwords_must_be_url_safe():
    lines = [ln for ln in ENV_PROD.splitlines() if ln.startswith(("POSTGRES_PASSWORD", "RABBITMQ_PASSWORD"))]
    assert lines and all(re.search(r"hex|url-?safe|urlsafe|percent|encode", ln, re.I) for ln in lines)


def test_redirect_honours_https_port_or_variable_is_not_offered():
    assert "HTTPS_PORT" in TLS or "HTTPS_PORT" not in ENV_PROD


@pytest.mark.parametrize("path", ["privkey.pem", "tls/live/x/privkey.pem", "server.key"])
def test_private_keys_are_git_ignored_anywhere(path):
    r = subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT)
    assert r.returncode == 0


def test_reload_loop_does_not_hide_failures():
    code = "\n".join(ln for ln in RELOAD.splitlines() if not ln.lstrip().startswith("#"))
    assert "/dev/null" not in code
