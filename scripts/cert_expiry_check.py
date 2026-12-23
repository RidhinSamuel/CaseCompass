"""Exit 1 when the TLS certificate served by HOST:PORT expires within DAYS days (or is unreadable).

    python scripts/cert_expiry_check.py frontend 443 14

Used as the healthcheck of the `certbot` service in docker-compose.prod.yml (CC-103, T-D9-9): it
checks what nginx actually serves, so it also catches a renewed certificate that nginx did not
reload. The certificate is not validated here (a self-signed one is fine); only its end date is.
Needs the `cryptography` package, which the certbot image has.
"""
import datetime
import os
import socket
import ssl
import sys


def days_left(der: bytes) -> float:
    from cryptography import x509

    cert = x509.load_der_x509_certificate(der)
    end = getattr(cert, "not_valid_after_utc", None)
    if end is None:  # cryptography < 42
        end = cert.not_valid_after.replace(tzinfo=datetime.timezone.utc)
    return (end - datetime.datetime.now(datetime.timezone.utc)).total_seconds() / 86400


def main(argv: list[str]) -> int:
    host, port, days = argv[1], int(argv[2]), float(argv[3])
    try:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        # nginx refuses a handshake without a known server name, so send DOMAIN as SNI.
        with socket.create_connection((host, port), timeout=10) as sock:
            with ctx.wrap_socket(sock, server_hostname=os.environ.get("DOMAIN", host)) as tls:
                left = days_left(tls.getpeercert(binary_form=True))
    except Exception as exc:  # noqa: BLE001 - any failure means "not healthy"
        print(f"cannot read the certificate from {host}:{port}: {exc}", file=sys.stderr)
        return 1
    print(f"certificate on {host}:{port} is valid for {left:.1f} more days")
    return 0 if left > days else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
