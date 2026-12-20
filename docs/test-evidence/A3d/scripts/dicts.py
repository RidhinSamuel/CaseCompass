"""In-process: size of the fairness dictionaries after many distinct users/IPs, and express turns per account."""
import asyncio, json, sys, time, tracemalloc
from app.core.config import settings
from app.services import pdf_isolation as pi

ANSWER = json.dumps({"text": "ok", "report": {"page_count": 1, "text_page_count": 1}})
def cmd(sleep):
    return [sys.executable, "-c", f"import time; time.sleep({sleep}); print({ANSWER!r})"]

async def many(n, conc=8):
    pi.worker_command = lambda: cmd(0)
    settings.pdf_extract_max_parallel = 2
    sem = asyncio.Semaphore(conc)
    codes = {}
    async def one(i):
        async with sem:
            try:
                await pi.extract_pdf_text_isolated(b"x", user_id=f"user-{i}", client_ip=f"10.{i//65536}.{(i//256)%256}.{i%256}")
                c = "ok"
            except pi.PdfReaderBusyError as e:
                c = e.status_code
            codes[c] = codes.get(c, 0) + 1
    tracemalloc.start()
    t = time.monotonic()
    await asyncio.gather(*[one(i) for i in range(n)])
    cur, peak = tracemalloc.get_traced_memory()
    st = pi._state()
    print(json.dumps({"distinct_users_ips": n, "seconds": round(time.monotonic() - t, 1), "codes": codes,
        "len_recent": len(pi._recent), "len_per_user": len(pi._per_user), "len_per_ip": len(pi._per_ip),
        "waiters": len(st.waiters), "busy": [st.general_busy, st.express_busy],
        "traced_kib": cur // 1024}))
    tracemalloc.stop()

async def express_turns():
    """One account, alone on the express lane (general slot held), with a file under the express box."""
    settings.pdf_extract_max_parallel = 2; settings.pdf_extract_reserved_slots = 1
    settings.pdf_extract_express_seconds = 1.0; settings.pdf_extract_queue_wait_seconds = 0.1
    settings.pdf_extract_timeout_seconds = 10; settings.pdf_extract_max_per_ip = 5
    pi._recent.clear()
    holder_cmd, att_cmd = cmd(6), cmd(0.7)
    import contextvars
    who = contextvars.ContextVar("who", default="holder")
    pi.worker_command = lambda: holder_cmd if who.get() == "holder" else att_cmd
    async def hold():
        await pi.extract_pdf_text_isolated(b"x", user_id="holder", client_ip="10.9.9.9")
    h = asyncio.ensure_future(hold()); await asyncio.sleep(0.3)
    who.set("att")
    turns = []
    for _ in range(4):
        try:
            await pi.extract_pdf_text_isolated(b"x", user_id="att", client_ip="10.9.9.8"); turns.append("ok")
        except pi.PdfReaderBusyError as e:
            turns.append(e.status_code)
    h.cancel(); await asyncio.gather(h, return_exceptions=True)
    print(json.dumps({"express_box_s": 1.0, "file_s": 0.7, "turns_in_window": turns,
                      "charged_s": round(pi._recent['att'].seconds, 2)}))

asyncio.run(many(1000)); asyncio.run(many(6000)); asyncio.run(express_turns())
