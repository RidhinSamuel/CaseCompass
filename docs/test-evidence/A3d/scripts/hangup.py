"""Hang-ups while waiting and while reading, from 8 accounts on 8 IPs; then check nothing leaked."""
import asyncio, json, os, random, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fair import make_account, upload, readers, P, client
async def hang(ip, tok, data, after):
    try:
        await asyncio.wait_for(upload(ip, tok, data), after)
        return "finished"
    except asyncio.TimeoutError:
        return "hung up"
async def main():
    bomb = open(f"{P}/bombA200.pdf", "rb").read(); small = open(f"{P}/one-page.pdf", "rb").read()
    accs = [(f"127.0.9.{i}", await make_account(f"127.0.9.{i}")) for i in range(1, 9)]
    rnd = random.Random(7); res = {}; maxr = 0
    for wave in range(5):
        outs = await asyncio.gather(*[hang(ip, t, bomb, rnd.choice([0.3, 0.6, 1.5, 3.0, 6.0])) for ip, t in accs])
        for o in outs: res[o] = res.get(o, 0) + 1
        maxr = max(maxr, readers()[0])
    await asyncio.sleep(1.5)
    after = readers()
    # every attacker account and IP must be able to parse again (per-user / per-IP counts given back)
    again = await asyncio.gather(*[upload(ip, t, small) for ip, t in accs[:4]])
    again2 = await asyncio.gather(*[upload(ip, t, small) for ip, t in accs[4:]])
    fresh = [(f"127.0.10.{i}", await make_account(f"127.0.10.{i}")) for i in range(1, 5)]
    conc = await asyncio.gather(*[upload(ip, t, small) for ip, t in fresh])
    print(json.dumps({"hangups": res, "readers_after_hangups": after, "same_accounts_again": [c for c, _, _ in again + again2],
                      "four_new_users_at_once": [c for c, _, _ in conc], "readers_end": readers()}))
asyncio.run(main())
