"""Register 8x / failed login 8x from one real client through nginx, with or without forged headers."""
import http.client, json, random, sys, urllib.parse, uuid
port, src, what, forge = int(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4] == "forge"
n = int(sys.argv[5]) if len(sys.argv) > 5 else 8
out = []
for i in range(n):
    c = http.client.HTTPConnection("127.0.0.1", port, source_address=(src, 0), timeout=20)
    h = {}
    if forge:
        h["X-Forwarded-For"] = f"203.0.113.{i+1}"
        h["X-Real-IP"] = f"203.0.113.{i+1}"
        h["Forwarded"] = f"for=203.0.113.{i+1}"
    if what == "register":
        body = json.dumps({"email": f"r{uuid.uuid4().hex[:10]}@example.com", "password": "Sup3r-secret-pass!", "full_name": "R"})
        h["Content-Type"] = "application/json"
        c.request("POST", "/api/auth/register", body, h)
    else:
        body = urllib.parse.urlencode({"username": f"nobody{uuid.uuid4().hex[:8]}@example.com", "password": "wrong-pass"})
        h["Content-Type"] = "application/x-www-form-urlencoded"
        c.request("POST", "/api/auth/login", body, h)
    r = c.getresponse(); r.read()
    out.append(f"{r.status}" + (f"(RA={r.getheader('Retry-After')})" if r.status == 429 else ""))
print(what, "forged" if forge else "plain", src, " ".join(out))
