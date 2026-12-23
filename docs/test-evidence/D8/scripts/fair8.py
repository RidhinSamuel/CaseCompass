"""T-A3-14 / D8 harness against a real uvicorn (2 workers). Every client binds its own 127.x.y.z source
address. Scenarios: churn3 (3 IPs, a fresh account per reader turn), ips6, ips8, ips16 (N accounts on N IPs,
2 loops each). A victim on its own IP uploads a one-page PDF every 0.5 s (after each answer). One JSON line
per run. `--run K` picks a different address block so runs never share counters.
Usage: PDF_DIR=... BASE=http://127.0.0.1:18480 python fair8.py SCENARIO --run K --dur 30"""
import argparse, asyncio, glob, json, os, statistics, time, uuid
import httpx

P = os.environ["PDF_DIR"]
BASE = os.environ.get("BASE", "http://127.0.0.1:18480")
PW = "Sup3r-secret-pass!"


def client(ip, timeout=90):
    return httpx.AsyncClient(base_url=BASE, transport=httpx.AsyncHTTPTransport(local_address=ip), timeout=timeout)


async def make_account(ip):
    async with client(ip) as c:
        email = f"d8{uuid.uuid4().hex[:12]}@example.com"
        r = await c.post("/api/auth/register", json={"email": email, "password": PW, "full_name": "T"})
        if r.status_code != 201:
            raise RuntimeError(f"register {ip}: {r.status_code} {r.text}")
        r = await c.post("/api/auth/login", data={"username": email, "password": PW})
        return r.json()["access_token"]


async def upload(ip, token, data, timeout=90):
    async with client(ip, timeout) as c:
        t = time.monotonic()
        r = await c.post("/api/documents/upload", headers={"Authorization": f"Bearer {token}"},
                         data={"title": "d8"}, files={"file": ("f.pdf", data, "application/pdf")})
        return r.status_code, time.monotonic() - t


def readers():
    alive = zomb = 0
    for st in glob.glob("/proc/[0-9]*/status"):
        try:
            txt = open(st).read(); cmd = open(st.replace("status", "cmdline"), "rb").read()
        except OSError:
            continue
        if b"app.services.pdf_worker" in cmd:
            if "State:\tZ" in txt: zomb += 1
            else: alive += 1
    return alive, zomb


async def scenario(attackers, duration, victim_ip, churn_pool, label):
    hostile = open(f"{P}/hostile.pdf", "rb").read()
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
            try:
                code, el = await upload(ip, tok, hostile)
            except Exception as e:
                code, el = type(e).__name__, 0.0
            att[code] = att.get(code, 0) + 1
            if code in (429, 503):
                if churn_pool is not None:
                    churn_pool[ip].append(tok)
                await asyncio.sleep(0.05)
    async def victim():
        res = []
        await asyncio.sleep(1.0)
        while time.monotonic() < end - 0.5:
            code, el = await upload(victim_ip, vtoken, small)
            res.append((code, round(el, 2)))
            await asyncio.sleep(0.5)
        return res
    tasks = [hog(ip, tok) for ip, tok, loops in attackers for _ in range(loops)]
    *_, v = await asyncio.gather(*tasks, victim())
    await asyncio.sleep(1)
    ok = [e for c, e in v if c == 201]
    codes = {}
    for c, _ in v: codes[c] = codes.get(c, 0) + 1
    allat = [e for _, e in v]
    print(json.dumps({"scenario": label, "victim_201": len(ok), "victim_total": len(v),
                      "victim_201_rate": round(len(ok) / len(v), 3) if v else None, "victim_codes": codes,
                      "victim_201_latency_s": {"min": min(ok), "median": statistics.median(ok), "max": max(ok)} if ok else None,
                      "victim_all_latency_max_s": max(allat) if allat else None,
                      "attacker_codes": att, "readers_after": readers()}), flush=True)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode"); ap.add_argument("--run", type=int, default=0); ap.add_argument("--dur", type=float, default=30)
    a = ap.parse_args()
    blk = 10 + a.run  # second octet: a block of addresses per run
    victim_ip = f"127.{blk}.250.1"
    if a.mode.startswith("ips"):
        n = int(a.mode[3:])
        accs = [(f"127.{blk}.1.{i}", await make_account(f"127.{blk}.1.{i}"), 2) for i in range(1, n + 1)]
        await scenario(accs, a.dur, victim_ip, None, f"{n} accounts x 2 loops, {n} IPs")
    elif a.mode.startswith("churn"):
        n = int(a.mode[5:])
        pool = {}
        for i in range(1, n + 1):
            ip = f"127.{blk}.2.{i}"; pool[ip] = []
            for k in range(8):  # registration allows 5/min per IP and process: register from other addresses
                pool[ip].append(await make_account(f"127.{blk}.{30 + i}.{k + 1}"))
        await scenario([(ip, None, 2) for ip in pool], a.dur, victim_ip, pool,
                       f"churn: {n} IPs x 2 loops, fresh account per reader turn")
    elif a.mode == "idle":  # single user, 1-page PDF, sequential: latency p50/p95
        tok = await make_account(victim_ip); small = open(f"{P}/one-page.pdf", "rb").read()
        lat = []
        for _ in range(40):
            code, el = await upload(victim_ip, tok, small); assert code == 201, code
            lat.append(el); await asyncio.sleep(0.2)
        lat.sort()
        print(json.dumps({"scenario": "single user, one-page PDF, 40 sequential uploads",
                          "p50_s": round(statistics.median(lat), 3), "p95_s": round(lat[int(.95 * len(lat)) - 1], 3),
                          "max_s": round(lat[-1], 3)}), flush=True)

asyncio.run(main())
