"""T-A3-11 retest harness against a real uvicorn. Each client binds its own 127.0.0.x source address."""
import argparse, asyncio, json, os, glob, statistics, sys, time, uuid
import httpx

P = os.environ.get("PDF_DIR", "pdfs")  # output folder of genpdf.py
BASE = "http://127.0.0.1:18300"
PW = "Sup3r-secret-pass!"

def client(ip, timeout=60):
    return httpx.AsyncClient(base_url=BASE, transport=httpx.AsyncHTTPTransport(local_address=ip), timeout=timeout)

async def make_account(ip):
    async with client(ip) as c:
        email = f"a3d{uuid.uuid4().hex[:12]}@example.com"
        r = await c.post("/api/auth/register", json={"email": email, "password": PW, "full_name": "T"})
        if r.status_code != 201:
            raise RuntimeError(f"register {ip}: {r.status_code} {r.text}")
        r = await c.post("/api/auth/login", data={"username": email, "password": PW})
        return r.json()["access_token"]

async def upload(ip, token, data, name="f.pdf", timeout=60):
    async with client(ip, timeout) as c:
        t = time.monotonic()
        r = await c.post("/api/documents/upload", headers={"Authorization": f"Bearer {token}"},
                         data={"title": "retest"}, files={"file": (name, data, "application/pdf")})
        return r.status_code, time.monotonic() - t, r.headers.get("retry-after")

def readers():
    """(alive readers, zombies) among children of the uvicorn workers."""
    alive = zomb = 0
    for st in glob.glob("/proc/[0-9]*/status"):
        try:
            txt = open(st).read()
            cmd = open(st.replace("status", "cmdline"), "rb").read()
        except OSError:
            continue
        if b"pdf_worker" in cmd or b"app.services.pdf_worker" in cmd:
            if "State:\tZ" in txt:
                zomb += 1
            else:
                alive += 1
    return alive, zomb

async def monitor(stop, out):
    while not stop.is_set():
        out.append(readers()); await asyncio.sleep(0.2)

async def scenario(attackers, attack_file, duration, victim_ip="127.0.1.250", churn_pool=None, label=""):
    """attackers: list of (ip, token, loops). churn_pool: dict ip -> list of tokens used once each."""
    data = open(f"{P}/{attack_file}", "rb").read()
    small = open(f"{P}/one-page.pdf", "rb").read()
    vtoken = await make_account(victim_ip)
    end = time.monotonic() + duration
    att = {}
    async def hog(ip, token):
        while time.monotonic() < end:
            tok = token
            if churn_pool is not None:
                if not churn_pool[ip]:
                    await asyncio.sleep(0.5); continue
                tok = churn_pool[ip].pop()
            el = 0.0
            try:
                code, el, _ = await upload(ip, tok, data)
            except Exception as e:
                code = type(e).__name__
            att[code] = att.get(code, 0) + 1
            if churn_pool is not None and code in (201, 422):  # used reader time: retire the account? keep reusing if under allowance
                pass
            if code in (429, 503):
                if churn_pool is not None and (code == 429 or el < 2.0):
                    churn_pool[ip].append(tok)  # refused before reading: account still fresh
                await asyncio.sleep(0.05)
    async def victim():
        res = []
        await asyncio.sleep(1.0)
        while time.monotonic() < end - 0.5:
            code, el, ra = await upload(victim_ip, vtoken, small)
            res.append((code, round(el, 2)))
            await asyncio.sleep(0.5)
        return res
    stop = asyncio.Event(); mon = []
    m = asyncio.ensure_future(monitor(stop, mon))
    tasks = [hog(ip, tok) for ip, tok, loops in attackers for _ in range(loops)]
    *_, v = await asyncio.gather(*tasks, victim())
    stop.set(); await m
    await asyncio.sleep(1)
    ok = [e for c, e in v if c == 201]
    codes = {}
    for c, _ in v:
        codes[c] = codes.get(c, 0) + 1
    print(json.dumps({"scenario": label, "victim_201": len(ok), "victim_total": len(v), "victim_codes": codes,
                      "victim_201_latency_s": [min(ok), max(ok)] if ok else None,
                      "attacker_codes": att, "max_readers_alive": max(a for a, z in mon), "max_zombies": max(z for a, z in mon),
                      "readers_after": readers()}), flush=True)
    return v

async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode"); ap.add_argument("--file", default="bombA200.pdf"); ap.add_argument("--dur", type=float, default=26)
    a = ap.parse_args()
    if a.mode == "two-ips":
        accs = [(f"127.0.2.{i}", await make_account(f"127.0.2.{i}"), 3) for i in (1, 2)]
        await scenario(accs, a.file, a.dur, label="2 accounts x 3 loops, 2 IPs")
    elif a.mode == "four-ips":
        accs = [(f"127.0.3.{i}", await make_account(f"127.0.3.{i}"), 2) for i in (1, 2, 3, 4)]
        await scenario(accs, a.file, a.dur, label="4 accounts x 2 loops, 4 IPs")
    elif a.mode == "two-one-ip":
        accs = [("127.0.4.1", await make_account("127.0.4.1"), 3) for _ in range(2)]
        await scenario(accs, a.file, a.dur, label="2 accounts x 3 loops, 1 IP")
    elif a.mode == "four-one-ip":
        accs = [("127.0.5.1", await make_account("127.0.5.1"), 2) for _ in range(4)]
        await scenario(accs, a.file, a.dur, label="4 accounts x 2 loops, 1 IP")
    elif a.mode.startswith("ips"):  # ipsN: N accounts on N IPs, 2 loops each
        n = int(a.mode[3:])
        accs = [(f"127.0.6.{i}", await make_account(f"127.0.6.{i}"), 2) for i in range(1, n + 1)]
        await scenario(accs, a.file, a.dur, label=f"{n} accounts x 2 loops, {n} IPs, {a.file}")
    elif a.mode.startswith("churn"):  # churnN: N IPs, each with a pool of fresh accounts, 2 loops per IP
        n = int(a.mode[5:])
        pool = {}
        for i in range(1, n + 1):
            ip = f"127.0.7.{i}"
            pool[ip] = []
            for k in range(8):  # 8 accounts per IP (registration: 5/min per IP and process)
                src = f"127.0.{70 + i}.{k + 1}"  # registered from elsewhere; used from ip
                pool[ip].append(await make_account(src))
        await scenario([(ip, None, 2) for ip in pool], a.file, a.dur, churn_pool=pool,
                       label=f"churn: {n} IPs x 2 loops, fresh account per reader turn, {a.file}")

if __name__ == "__main__":
    asyncio.run(main())
