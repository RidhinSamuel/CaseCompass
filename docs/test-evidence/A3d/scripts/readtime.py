import asyncio, sys, time, os, glob
from app.core.config import settings
from app.services import pdf_isolation

async def sample(stop, peaks):
    me = os.getpid()
    while not stop.is_set():
        for st in glob.glob("/proc/[0-9]*/status"):
            try:
                txt = open(st).read()
                if f"PPid:\t{me}\n" in txt:
                    d = dict(l.split(":\t", 1) for l in txt.splitlines() if ":\t" in l)
                    pid = st.split("/")[2]
                    peaks[pid] = max(peaks.get(pid, 0), int(d.get("VmPeak", "0 kB").split()[0]) // 1024)
            except Exception:
                pass
        await asyncio.sleep(0.05)

async def main():
    print(f"cap={settings.pdf_extract_memory_mb} MB timeout={settings.pdf_extract_timeout_seconds}s")
    for path in sys.argv[1:]:
        data = open(path, "rb").read()
        stop, peaks = asyncio.Event(), {}
        s = asyncio.ensure_future(sample(stop, peaks))
        t = time.monotonic()
        try:
            text, rep = await pdf_isolation.extract_pdf_text_isolated(data, user_id="u", client_ip="1.1.1.1")
            res = f"OK pages={rep.page_count} text_pages={rep.text_page_count} chars={len(text)}"
        except Exception as e:
            res = f"{type(e).__name__}: {e}"
        el = time.monotonic() - t
        stop.set(); await s
        print(f"{os.path.basename(path)} bytes={len(data)} {el:.2f}s VmPeak={max(peaks.values(), default=0)} MB -> {res}")

asyncio.run(main())
