"""T-D8 kill -9 of an API worker during hostile parses: leaked readers, leaked slots/usage?
Env: PDF_DIR, BASE, SERVER_PID (the uvicorn supervisor), REDIS_DB (for key listing). Run by run_kill9.sh."""
import asyncio, glob, json, os, signal, subprocess, sys, time
sys.argv = [sys.argv[0]]  # td8 is imported for its helpers only
os.environ.setdefault("PDF_DIR", ".")
import importlib.util
spec = importlib.util.spec_from_file_location("h", os.path.join(os.path.dirname(os.path.abspath(__file__)), "td8.py"))
h = importlib.util.module_from_spec(spec); spec.loader.exec_module(h)

SERVER = int(os.environ["SERVER_PID"])


def workers():
    out = []
    for st in glob.glob("/proc/[0-9]*/status"):
        try:
            f = dict(l.split(":\t", 1) for l in open(st).read().splitlines() if ":\t" in l)
        except OSError:
            continue
        if f.get("PPid", "").strip() == str(SERVER) and "python" in f.get("Name", ""):
            out.append(int(st.split("/")[2]))
    return sorted(out)


def reader_pids():
    out = {}
    for st in glob.glob("/proc/[0-9]*/status"):
        try:
            cmd = open(st.replace("status", "cmdline"), "rb").read()
            if b"app.services.pdf_worker" not in cmd:
                continue
            f = dict(l.split(":\t", 1) for l in open(st).read().splitlines() if ":\t" in l)
            out[int(st.split("/")[2])] = (int(f["PPid"]), f["State"][0])
        except (OSError, KeyError):
            continue
    return out


async def main():
    blk = 150
    hostile = open(f"{h.P}/hostile.pdf", "rb").read(); small = open(f"{h.P}/one-page.pdf", "rb").read()
    users = [(f"127.{blk}.1.{i}", await h.make_account(f"127.{blk}.1.{i}")) for i in range(1, 7)]
    print("workers before:", workers(), flush=True)
    res = {}
    async def go(ip, tok):
        try:
            res[ip] = (await h.upload(ip, tok, hostile, timeout=60))[:2]
        except Exception as e:
            res[ip] = (type(e).__name__, 0)
    tasks = [asyncio.ensure_future(go(ip, tok)) for ip, tok in users]
    await asyncio.sleep(4)
    rd = reader_pids(); print("readers while parsing:", rd, flush=True)
    ws = workers()
    victim = next((w for w in ws if any(p == w for p, _ in rd.values())), ws[0])
    print("kill -9 worker", victim, flush=True)
    t_kill = time.monotonic()
    os.kill(victim, signal.SIGKILL)
    for s in (1, 3, 6, 12, 20, 35):
        await asyncio.sleep(max(0, s - (time.monotonic() - t_kill)))
        rd = reader_pids()
        print(f"t+{s}s workers {workers()} readers {rd}", flush=True)
    await asyncio.gather(*tasks)
    print("client results (code, secs):", {ip: res[ip] for ip in sorted(res)}, flush=True)
    # same users again: caps/usage after the kill, plus a fresh user
    ok = []
    for ip, tok in users:
        ok.append((await h.upload(ip, tok, small, timeout=60))[:2])
    print("same six users, one-page PDF after the kill:", ok, flush=True)
    print("readers at the end:", reader_pids(), flush=True)

asyncio.run(main())
