"""CC-103: docker-compose.prod.yml and the nginx TLS config keep their security properties.

These are file-level checks (no Docker needed); the real run is in CI (`prod-compose` job) and in
docs/test-evidence/D9/.
"""
import os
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
ENV_PROD = (ROOT / "prod.env.example").read_text()
RELOAD = (ROOT / "frontend" / "nginx-reload-loop.sh").read_text()
BOOTSTRAP = ROOT / "scripts" / "tls_bootstrap.sh"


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
    assert "https://${DOMAIN" in env["CORS_ORIGINS"]
    assert "http://" not in env["CORS_ORIGINS"]


@pytest.mark.parametrize("name", ["JWT_SECRET_KEY", "POSTGRES_PASSWORD", "RABBITMQ_PASSWORD", "REDIS_PASSWORD", "DOMAIN"])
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
    assert "return 308 https://${DOMAIN}$port_suffix$request_uri;" in TLS  # never the request Host header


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
    for name in ("DOMAIN", "ACME_EMAIL", "JWT_SECRET_KEY", "POSTGRES_PASSWORD", "RABBITMQ_PASSWORD", "REDIS_PASSWORD"):
        assert re.search(rf"^{name}=", ENV_PROD, re.M)


def test_ci_validates_the_prod_compose_file():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    assert "docker-compose.prod.yml" in ci and "config -q" in ci


# ---- Fixes for the tester's defects T-D9-1 to T-D9-10 (batch D9 fixes) ----
import importlib.util  # noqa: E402
import subprocess  # noqa: E402

COMPOSE_TEXT = PROD_TEXT


def test_every_long_running_service_restarts_after_a_host_restart():
    for name, svc in PROD["services"].items():
        if name == "migrate":
            assert svc["restart"] == "no"
        else:
            assert svc["restart"] == "unless-stopped", name


def test_api_is_proxied_through_a_variable_so_a_recreated_container_is_found():
    assert "proxy_pass http://$api_upstream;" in TLS
    assert "set $api_upstream backend:8000;" in TLS
    assert "proxy_pass http://backend" not in TLS


def test_default_server_refuses_unknown_names_and_host_is_pinned():
    assert re.search(r"listen 443 ssl default_server;[^}]*ssl_reject_handshake on;[^}]*return 444;", TLS, re.S)
    assert "proxy_set_header Host $host;" not in TLS
    assert "proxy_set_header Host ${DOMAIN}$port_suffix;" in TLS


def test_redirect_is_308_and_adds_a_non_default_port():
    assert "return 308 https://${DOMAIN}$port_suffix$request_uri;" in TLS
    assert re.search(r'map "\$\{PUBLIC_HTTPS_PORT\}" \$port_suffix\s*{\s*"443"\s+"";', TLS)
    env = PROD["services"]["frontend"]["environment"]
    assert env["PUBLIC_HTTPS_PORT"] == "${HTTPS_PORT:-443}"


def test_acme_webroot_does_not_follow_symlinks():
    block = TLS[TLS.index("location /.well-known/acme-challenge/"):]
    assert "disable_symlinks on;" in block[: block.index("}")]


def test_trusted_proxy_block_is_off_by_default():
    assert "set_real_ip_from ${TRUSTED_PROXY_CIDR};" in TLS
    assert "real_ip_header X-Forwarded-For;" in TLS
    env = PROD["services"]["frontend"]["environment"]
    assert env["TRUSTED_PROXY_CIDR"] == "${TRUSTED_PROXY_CIDR:-127.0.0.1}"
    assert "0.0.0.0/0" not in TLS + COMPOSE_TEXT


def test_redis_has_a_password_and_the_url_carries_it():
    cmd = PROD["services"]["redis"]["command"]
    assert "--requirepass" in cmd
    assert ":${REDIS_PASSWORD:?" in PROD["services"]["backend"]["environment"]["REDIS_URL"]


def test_ip_range_excludes_the_proxy_address():
    import ipaddress

    cfg = PROD["networks"]["default"]["ipam"]["config"][0]
    rng = cfg["ip_range"].split(":-")[1].rstrip("}")
    proxy = PROD["services"]["frontend"]["networks"]["default"]["ipv4_address"].split(":-")[1].rstrip("}")
    assert ipaddress.ip_address(proxy) not in ipaddress.ip_network(rng)
    assert ipaddress.ip_network(rng).subnet_of(ipaddress.ip_network(cfg["subnet"].split(":-")[1].rstrip("}")))


def test_certbot_healthcheck_checks_the_served_certificate():
    hc = PROD["services"]["certbot"]["healthcheck"]["test"]
    assert "cert_expiry_check.py" in " ".join(hc) and "frontend" in hc


def test_reload_loop_logs_failures_to_the_container_log():
    assert ">&2" in RELOAD and "nginx -t" in RELOAD


def test_secret_files_of_every_kind_are_git_ignored():
    for path in ("certs/live/x/privkey.pem", "letsencrypt/live/a/fullchain.pem", "a/b/server.key", "cert.pem"):
        assert subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT).returncode == 0, path


def test_no_key_or_certificate_file_is_tracked():
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    bad = [f for f in files if re.search(r"\.(pem|key|p12|pfx)$|(^|/)(privkey|fullchain)[^/]*$", f)]
    assert bad == []
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    assert "No private key or certificate file is tracked" in ci


def test_bootstrap_restores_the_placeholder_when_certbot_fails_and_removes_it_on_success(tmp_path):
    def run(docker_script):
        certs = tmp_path / "certs"
        live = certs / "live" / "example.org"
        if live.exists():
            subprocess.run(["rm", "-rf", str(certs)], check=True)
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir(exist_ok=True)
        stub = bin_dir / "docker"
        stub.write_text(docker_script)
        stub.chmod(0o755)
        env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "DOMAIN": "example.org",
               "ACME_EMAIL": "a@example.org", "CERTS_DIR": str(certs)}
        r = subprocess.run([str(BOOTSTRAP)], env=env, capture_output=True, text=True)
        return r, live, certs

    r, live, certs = run('#!/bin/sh\ncase "$*" in *certonly*) exit 1;; esac\nexit 0\n')
    assert r.returncode != 0
    assert (live / "fullchain.pem").exists() and (live / ".placeholder").exists()
    assert not (certs / "placeholder-example.org").exists()

    r, live, certs = run('#!/bin/sh\nexit 0\n')
    assert r.returncode == 0, r.stderr
    assert not (certs / "placeholder-example.org").exists()


def test_cert_expiry_check_reports_days_left(tmp_path):
    pytest.importorskip("cryptography")
    import datetime as dt

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(x509.oid.NameOID.COMMON_NAME, "x")])
    now = dt.datetime.now(dt.UTC)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(1).not_valid_before(now).not_valid_after(now + dt.timedelta(days=10))
            .sign(key, hashes.SHA256()))
    spec = importlib.util.spec_from_file_location("cert_expiry_check", ROOT / "scripts" / "cert_expiry_check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    left = mod.days_left(cert.public_bytes(serialization.Encoding.DER))
    assert 9.9 < left < 10.1
