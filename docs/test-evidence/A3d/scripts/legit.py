"""Legitimate load: N users on N IPs upload the same large PDF at the same moment."""
import asyncio, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fair import make_account, upload, P
async def main(fname, n, base):
    data = open(f"{P}/{fname}", "rb").read()
    accs = [(f"127.0.{base}.{i}", await make_account(f"127.0.{base}.{i}")) for i in range(1, n + 1)]
    res = await asyncio.gather(*[upload(ip, t, data, timeout=90) for ip, t in accs])
    print(json.dumps({"file": fname, "users": n, "results": [(c, round(e, 1)) for c, e, _ in res]}))
asyncio.run(main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3])))
