"""Tester D9 (CC-103): defects found in docker-compose.prod.yml, the nginx TLS template and the scripts.

File-level checks only (no Docker). Each `xfail(strict=True)` test states the behaviour the defect
row T-D9-n in docs/REQUIREMENTS.md asks for and fails on the code as delivered; when the developer
fixes the defect the strict xfail turns red (XPASS) and the marker must be removed. The measured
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


@pytest.mark.xfail(strict=True, reason="T-D9-1: nginx resolves `backend` once at start; a redeployed API gets a new IP and /api is 502 until a reload (up to 12 h)")
def test_nginx_re_resolves_the_backend_name():
    assert re.search(r"^\s*resolver\s+127\.0\.0\.11", TLS, re.M)


@pytest.mark.xfail(strict=True, reason="T-D9-2: restart on-failure:5 does not bring the worker back after a Docker daemon or host restart")
def test_worker_restarts_after_a_host_restart():
    assert PROD["services"]["worker"]["restart"] in ("always", "unless-stopped")


@pytest.mark.xfail(strict=True, reason="T-D9-3: tls_bootstrap.sh overwrites and deletes an existing real certificate before certbot has issued a new one")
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


@pytest.mark.xfail(strict=True, reason="T-D9-4: nginx's fixed address is not reserved; a dynamic container can take it and nginx then fails to start")
def test_fixed_proxy_address_is_outside_the_dynamic_pool():
    ipam = PROD["networks"]["default"]["ipam"]["config"][0]
    assert "ip_range" in ipam


@pytest.mark.xfail(strict=True, reason="T-D9-5: any Host header is served and forwarded; the API's redirects then point at the forged host")
def test_unknown_hosts_are_rejected_or_host_is_pinned():
    pinned = re.search(r"proxy_set_header\s+Host\s+\$\{DOMAIN\}", TLS)
    rejected = "default_server" in TLS and "ssl_reject_handshake on" in TLS
    assert pinned or rejected


@pytest.mark.xfail(strict=True, reason="T-D9-6: passwords go into DATABASE_URL / RABBITMQ_URL unencoded; '@ / : #' silently change the parsed host")
def test_env_example_says_passwords_must_be_url_safe():
    lines = [ln for ln in ENV_PROD.splitlines() if ln.startswith(("POSTGRES_PASSWORD", "RABBITMQ_PASSWORD"))]
    assert lines and all(re.search(r"hex|url-?safe|urlsafe|percent|encode", ln, re.I) for ln in lines)


@pytest.mark.xfail(strict=True, reason="T-D9-7: HTTPS_PORT is offered but the port-80 redirect has no port, so a non-443 HTTPS_PORT redirects to a closed port")
def test_redirect_honours_https_port_or_variable_is_not_offered():
    assert "HTTPS_PORT" in TLS or "HTTPS_PORT" not in ENV_PROD


@pytest.mark.xfail(strict=True, reason="T-D9-8: only a directory named certs/ is ignored; CERTS_DIR is configurable and *.pem / *.key are not ignored")
@pytest.mark.parametrize("path", ["privkey.pem", "tls/live/x/privkey.pem", "server.key"])
def test_private_keys_are_git_ignored_anywhere(path):
    r = subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT)
    assert r.returncode == 0


@pytest.mark.xfail(strict=True, reason="T-D9-9: the reload loop discards all output, so a failed reload after renewal is invisible")
def test_reload_loop_does_not_hide_failures():
    code = "\n".join(ln for ln in RELOAD.splitlines() if not ln.lstrip().startswith("#"))
    assert "/dev/null" not in code
