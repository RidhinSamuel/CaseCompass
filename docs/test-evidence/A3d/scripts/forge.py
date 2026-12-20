"""Send requests with forged client-IP headers from a chosen source address; print status."""
import http.client, json, sys, uuid
port, src, mode = int(sys.argv[1]), sys.argv[2], sys.argv[3]
cases = [
    ("none", {}),
    ("xff-single", {"X-Forwarded-For": "203.0.113.99"}),
    ("xff-multi", {"X-Forwarded-For": "203.0.113.99, 198.51.100.1, 10.0.0.1"}),
    ("xff-two-headers", [("X-Forwarded-For", "203.0.113.98"), ("X-Forwarded-For", "203.0.113.97")]),
    ("xff-ipv6", {"X-Forwarded-For": "2001:db8::1"}),
    ("xff-ipv6-bracket-port", {"X-Forwarded-For": "[2001:db8::2]:443"}),
    ("xff-garbage", {"X-Forwarded-For": "not-an-ip;<script>, , ,"}),
    ("xff-loopback", {"X-Forwarded-For": "127.0.0.1"}),
    ("xff-trusted-proxy", {"X-Forwarded-For": "172.29.250.10"}),
    ("xff-very-long", {"X-Forwarded-For": ", ".join(f"203.0.{i//250}.{i%250}" for i in range(600))}),
    ("x-real-ip", {"X-Real-IP": "203.0.113.50"}),
    ("forwarded", {"Forwarded": "for=203.0.113.51;proto=https;host=evil.example"}),
    ("x-forwarded-host", {"X-Forwarded-Host": "evil.example", "X-Forwarded-Port": "443"}),
    ("x-forwarded-proto", {"X-Forwarded-Proto": "https"}),
    ("x-client-ip-etc", {"X-Client-IP": "203.0.113.52", "True-Client-IP": "203.0.113.53", "CF-Connecting-IP": "203.0.113.54", "X-Cluster-Client-IP": "203.0.113.55"}),
]
for name, hdrs in cases:
    c = http.client.HTTPConnection("127.0.0.1", port, source_address=(src, 0), timeout=20)
    items = hdrs.items() if isinstance(hdrs, dict) else hdrs
    if mode == "health":
        c.putrequest("GET", f"/api/probe?case={name}")
        body = b""
    else:  # register
        c.putrequest("POST", "/api/auth/register")
        body = json.dumps({"email": f"f{uuid.uuid4().hex[:10]}@example.com", "password": "Sup3r-secret-pass!", "full_name": "X"}).encode()
        c.putheader("Content-Type", "application/json")
        c.putheader("Content-Length", str(len(body)))
    for k, v in items:
        c.putheader(k, v)
    c.endheaders(body)
    r = c.getresponse(); r.read()
    print(f"{name:24s} {r.status}")
