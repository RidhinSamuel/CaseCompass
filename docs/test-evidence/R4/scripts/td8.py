"""Independent tester harness for D8 (T-A3-14): load against a real uvicorn (2 workers).

Every client binds its own 127.x.y.z source address. One JSON line per run.
  PDF_DIR=... BASE=http://127.0.0.1:18500 SERVER_PID=... python td8.py --n 24 --run 3 --dur 30
Options:
  --n N          attacker addresses (one account each, --loops parallel uploads per address)
  --kind         hostile (default; the 610,929-byte slow file) | tiny (valid one-page PDFs, no pause)
  --rotate K     K pre-registered accounts per address; every turn uses a fresh one (0 = one account)
  --cancel S     attackers hang up S seconds after sending (0 = wait for the answer)
  --xff          attackers send a random X-Forwarded-For and X-Real-IP with every request
  --victim       small (one-page PDF every 0.5 s, default) | big (100-page honest PDF with retry on 503)
                 | two (two honest users, one-page PDFs) | none
  --monitor      sample /health and a login every 0.5 s from a separate address (+ threads, RSS, db conns)
  --slow M       M slowloris uploads (valid headers, 1 body byte every 2 s) spread over 10 addresses
"""
import argparse, asyncio, glob, json, os, random, statistics, subprocess, time, uuid
import httpx

P = os.environ["PDF_DIR"]
BASE = os.environ.get("BASE", "http://127.0.0.1:18500")
HOST, PORT = BASE.split("//")[1].split(":")
PW = "Sup3r-secret-pass!"
DB = os.environ.get("DB", "case_r4")


def client(ip, timeout=120):
    return httpx.AsyncClient(base_url=BASE, transport=httpx.AsyncHTTPTransport(local_address=ip), timeout=timeout)


async def make_account(ip, with_email=False):
    async with client(ip) as c:
        email = f"td8{uuid.uuid4().hex[:12]}@example.com"
        r = await c.post("/api/auth/register", json={"email": email, "password": PW, "full_name": "T"})
        if r.status_code != 201:
            raise RuntimeError(f"register {ip}: {r.status_code} {r.text}")
        r = await c.post("/api/auth/login", data={"username": email, "password": PW})
        tok = r.json()["access_token"]
        return (tok, email) if with_email else tok


async def upload(ip, token, data, timeout=120, hang_up=0.0, headers=None):
    h = {"Authorization": f"Bearer {token}"}
    if headers:
        h.update(headers)
    async with client(ip, timeout) as c:
        t = time.monotonic()
        coro = c.post("/api/documents/upload", headers=h, data={"title": "td8"},
                      files={"file": ("f.pdf", data, "application/pdf")})
        if hang_up:
            try:
                r = await asyncio.wait_for(coro, hang_up)
            except asyncio.TimeoutError:
                return "hungup", time.monotonic() - t, None
        else:
            r = await coro
        return r.status_code, time.monotonic() - t, r.headers.get("retry-after")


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


def server_stats():
    """threads and RSS (MB) of the uvicorn workers (children of SERVER_PID)."""
    pid = os.environ.get("SERVER_PID")
    out = []
    if not pid:
        return out
    for st in glob.glob("/proc/[0-9]*/status"):
        try:
            txt = open(st).read()
        except OSError:
            continue
        f = dict(l.split(":\t", 1) for l in txt.splitlines() if ":\t" in l)
        if f.get("PPid", "").strip() == pid and "python" in f.get("Name", ""):
            out.append((int(f["Threads"]), int(f.get("VmRSS", "0 kB").split()[0]) // 1024))
    return out


def db_conns():
    try:
        r = subprocess.run(["psql", "-h", "localhost", "-p", "15444", "-U", "postgres", "-d", DB, "-Atc",
                            f"select count(*) from pg_stat_activity where datname='{DB}'"],
                           capture_output=True, text=True, timeout=5, env={**os.environ, "PGPASSWORD": "postgres"})
        return int(r.stdout.strip())
    except Exception:
        return -1


async def monitor(ip, email, stop, res, tok=None):
    lat_h, lat_l, lat_d, codes, errs, threads, rss, dbc = [], [], [], {}, 0, 0, 0, 0
    i = 0
    async with client(ip, 30) as c:
        while not stop.is_set():
            try:
                t = time.monotonic(); r = await c.get("/health"); lat_h.append(time.monotonic() - t)
                if r.status_code != 200: errs += 1
                if i % 4 == 0:
                    t = time.monotonic()
                    r = await c.post("/api/auth/login", data={"username": email, "password": PW})
                    lat_l.append(time.monotonic() - t)
                    if r.status_code != 200: errs += 1
                    if tok:  # an authenticated read that needs a pooled DB connection
                        t = time.monotonic()
                        r = await c.get("/api/documents", headers={"Authorization": f"Bearer {tok}"})
                        lat_d.append(time.monotonic() - t)
                        codes[r.status_code] = codes.get(r.status_code, 0) + 1
            except Exception:
                errs += 1
            if i % 4 == 0:
                st = server_stats()
                threads = max(threads, sum(t for t, _ in st)); rss = max(rss, sum(r for _, r in st))
                dbc = max(dbc, await asyncio.to_thread(db_conns))
            i += 1
            await asyncio.sleep(0.5)
    mx = lambda l: round(max(l), 2) if l else None
    res.update({"health_max_s": mx(lat_h), "health_median_s": round(statistics.median(lat_h), 3) if lat_h else None,
                "login_max_s": mx(lat_l), "list_max_s": mx(lat_d), "list_codes": codes,
                "list_median_s": round(statistics.median(lat_d), 3) if lat_d else None, "monitor_errors": errs, "server_threads_max": threads,
                "server_rss_mb_max": rss, "db_conns_max": dbc, "health_samples": len(lat_h)})


async def slowloris(ip, token, stop, count):
    """Valid headers and a multipart start, then 1 byte every 2 s; Content-Length claims 600 kB."""
    bnd = "b" + uuid.uuid4().hex
    pre = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"title\"\r\n\r\ntd8\r\n--{bnd}\r\n"
           f"Content-Disposition: form-data; name=\"file\"; filename=\"f.pdf\"\r\nContent-Type: application/pdf\r\n\r\n%PDF-1.4\n").encode()
    clen = len(pre) + 600000
    head = (f"POST /api/documents/upload HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer {token}\r\n"
            f"Content-Type: multipart/form-data; boundary={bnd}\r\nContent-Length: {clen}\r\n\r\n").encode()
    try:
        sock_r, sock_w = await asyncio.open_connection(HOST, int(PORT), local_addr=(ip, 0))
    except Exception:
        return
    count[0] += 1
    try:
        sock_w.write(head + pre); await sock_w.drain()
        while not stop.is_set():
            sock_w.write(b"0"); await sock_w.drain()
            await asyncio.sleep(2)
    except Exception:
        pass
    finally:
        sock_w.close()


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=8); ap.add_argument("--loops", type=int, default=2)
    ap.add_argument("--kind", default="hostile"); ap.add_argument("--rotate", type=int, default=0)
    ap.add_argument("--cancel", type=float, default=0); ap.add_argument("--xff", action="store_true")
    ap.add_argument("--victim", default="small"); ap.add_argument("--monitor", action="store_true")
    ap.add_argument("--slow", type=int, default=0); ap.add_argument("--run", type=int, default=0)
    ap.add_argument("--dur", type=float, default=30); ap.add_argument("--label", default="")
    ap.add_argument("--deadline", type=float, default=150); ap.add_argument("--attack-file", default=None)
    a = ap.parse_args()
    blk = 20 + a.run
    hostile = open(f"{P}/hostile.pdf", "rb").read()
    small = open(f"{P}/one-page.pdf", "rb").read()
    big = open(f"{P}/honest100.pdf", "rb").read()
    payload = open(f"{P}/{a.attack_file}", "rb").read() if a.attack_file else (hostile if a.kind == "hostile" else small)
    victim_ip, victim2_ip, mon_ip = f"127.{blk}.250.1", f"127.{blk}.250.2", f"127.{blk}.250.3"
    # accounts
    pool = {}
    atk = []
    for i in range(1, a.n + 1):
        ip = f"127.{blk}.{1 + i // 250}.{1 + i % 250}"
        if a.rotate:
            pool[ip] = [await make_account(f"127.{blk}.{40 + (i * 7 + k) % 200}.{1 + (i + k) % 250}") for k in range(a.rotate)]
        else:
            atk.append((ip, await make_account(ip)))
    ips = list(pool) if a.rotate else [ip for ip, _ in atk]
    vtok = await make_account(victim_ip)
    v2tok = await make_account(victim2_ip) if a.victim == "two" else None
    mon_email = mon_tok = None
    if a.monitor:
        mon_tok, mon_email = await make_account(mon_ip, with_email=True)
    slowtok = []
    if a.slow:
        slowtok = [(f"127.{blk}.200.{k + 1}", await make_account(f"127.{blk}.200.{k + 1}")) for k in range(10)]
    stop = asyncio.Event()
    att, hung = {}, [0]
    slow_count = [0]
    t0 = time.monotonic()

    async def hog(ip, token):
        while not stop.is_set():
            tok = token
            if a.rotate:
                if not pool[ip]:
                    await asyncio.sleep(0.5); continue
                tok = pool[ip].pop()
            hdr = {"X-Forwarded-For": f"10.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,254)}",
                   "X-Real-IP": f"10.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,254)}"} if a.xff else None
            try:
                code, el, _ = await upload(ip, tok, payload, hang_up=a.cancel, headers=hdr)
            except Exception as e:
                code = type(e).__name__
            att[code] = att.get(code, 0) + 1
            if a.rotate and code in (429, 503, "hungup"):
                pool[ip].append(tok)
            if code in (429, 503):
                await asyncio.sleep(0.05)

    async def victim(ip, tok, lab):
        res = []
        await asyncio.sleep(1.0)
        end = t0 + a.dur
        while time.monotonic() < end - 0.5:
            code, el, _ = await upload(ip, tok, small)
            res.append((code, round(el, 2)))
            await asyncio.sleep(0.5)
        return lab, res

    async def bigvictim():
        res = []
        await asyncio.sleep(2.0)
        s = time.monotonic()
        while time.monotonic() - s < a.deadline:
            t = time.monotonic()
            code, el, ra = await upload(victim_ip, vtok, big)
            res.append((code, round(el, 1), round(t - s, 1)))
            if code == 201:
                break
            await asyncio.sleep(float(ra or 5))
        return "big", res

    tasks = []
    if a.rotate:
        tasks += [asyncio.ensure_future(hog(ip, None)) for ip in ips for _ in range(a.loops)]
    else:
        tasks += [asyncio.ensure_future(hog(ip, tok)) for ip, tok in atk for _ in range(a.loops)]
    mon_res = {}
    mon = asyncio.ensure_future(monitor(mon_ip, mon_email, stop, mon_res, mon_tok)) if a.monitor else None
    slows = [asyncio.ensure_future(slowloris(ip, tok, stop, slow_count)) for ip, tok in slowtok for _ in range(a.slow // 10)]
    vics = []
    if a.victim == "small": vics = [victim(victim_ip, vtok, "victim")]
    elif a.victim == "two": vics = [victim(victim_ip, vtok, "victim"), victim(victim2_ip, v2tok, "victim2")]
    elif a.victim == "big": vics = [bigvictim()]
    elif a.victim == "none": vics = [asyncio.sleep(a.dur)]
    outs = await asyncio.gather(*vics)
    peak_readers = readers()
    stop.set()
    await asyncio.gather(*tasks, return_exceptions=True)
    for s in slows: s.cancel()
    if mon: await mon
    await asyncio.sleep(1)
    out = {"label": a.label, "n": a.n, "kind": a.kind, "rotate": a.rotate, "cancel": a.cancel, "xff": a.xff,
           "victim": a.victim, "slow_open": slow_count[0], "attacker_codes": att, "readers_after": readers(),
           "readers_peak": peak_readers, "elapsed_s": round(time.monotonic() - t0, 1)}
    for o in outs:
        if not isinstance(o, tuple):
            continue
        lab, v = o
        if lab == "big":
            out["big"] = v
            ok = [x for x in v if x[0] == 201]
            out["big_time_to_success_s"] = (ok[0][2] + ok[0][1]) if ok else None
            out["big_attempts"] = len(v)
            continue
        ok = [e for c, e in v if c == 201]
        codes = {}
        for c, _ in v: codes[c] = codes.get(c, 0) + 1
        out[lab] = {"201": len(ok), "total": len(v), "rate": round(len(ok) / len(v), 3) if v else None,
                    "codes": codes, "lat_201_median": statistics.median(ok) if ok else None,
                    "lat_201_max": max(ok) if ok else None, "lat_all_max": max(e for _, e in v) if v else None}
    out.update(mon_res)
    print(json.dumps(out), flush=True)

if __name__ == "__main__":
    asyncio.run(main())
