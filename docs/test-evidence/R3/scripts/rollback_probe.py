"""R3: after the upload route's db.rollback() and a reader wait, does the request still store the document
for the right user with the right fields, and do the per-user caps still apply? 4 hostile addresses keep the
reader busy so the victim really waits."""
import asyncio, os, sys, time, uuid, httpx
sys.path.insert(0, os.path.join(os.environ["SC"]))
import td8
from td8 import make_account, upload, client
P = os.environ["PDF_DIR"]
async def main():
    hostile = open(f"{P}/hostile.pdf", "rb").read(); small = open(f"{P}/one-page.pdf", "rb").read()
    blk = int(sys.argv[1])
    atk = [(f"127.{blk}.1.{i}", await make_account(f"127.{blk}.1.{i}")) for i in range(1, 7)]
    vip = f"127.{blk}.9.1"; vtok = await make_account(vip)
    stop = asyncio.Event()
    async def hog(ip, tok):
        while not stop.is_set():
            try: await upload(ip, tok, hostile)
            except Exception: pass
    tasks = [asyncio.ensure_future(hog(ip, t)) for ip, t in atk for _ in range(2)]
    await asyncio.sleep(2)
    out = []
    async with client(vip, 120) as c:
        h = {"Authorization": f"Bearer {vtok}"}
        for k in range(3):
            t = time.monotonic()
            r = await c.post("/api/documents/upload", headers=h, data={"title": f"R3 rollback {k}", "case_id": "R3-CASE", "tags": ["alpha", "beta"]},
                             files={"file": ("f.pdf", small, "application/pdf")})
            out.append((r.status_code, round(time.monotonic() - t, 2), r.json() if r.status_code == 201 else r.text[:80]))
            await asyncio.sleep(0.5)
        lst = (await c.get("/api/documents", headers=h)).json()
        me = (await c.get("/api/auth/me", headers=h)).json()
    stop.set(); await asyncio.gather(*tasks, return_exceptions=True)
    for code, el, body in out:
        if code == 201:
            print("201 after", el, "s:", {k: body[k] for k in ("title", "case_id", "tags", "source", "status", "source_filename")}, "user_ok", body["user_id"] == me["id"])
        else: print(code, el, body)
    print("list:", [(d["title"], d["case_id"], d["tags"], d["user_id"] == me["id"]) for d in lst])
asyncio.run(main())
