"""Tester (B1): poisoned values written straight into the real Redis must be a miss (never a
500, never another user's data). Usage: python api_poison.py"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from api_helpers import R, paste, search, user, wait_ready  # noqa: E402

A = user("poison-a")


def show(label, res):
    code, xc, cache, ms, j = res
    print(f"{label:58s} {code} cache={cache} {ms:7.1f} ms")
    return j

print("--- poisoned values written directly into Redis")
B = user("poison")
paste(B, "The deposit is refundable within thirty days of handover.", title="Deposit")
wait_ready(B)
QB = "When is the deposit refundable?"
j = show("B first search (miss, stored)", search(B, QB))
keys = [k for k in R.scan_iter(f"cc:*:qc:{B.uid}:*")]
assert len(keys) == 1, keys
key = keys[0]
good = R.get(key)
val = json.loads(good)
cases = {
    "forged user_id in value": json.dumps({**val, "user_id": A.uid}),
    "bad json": "{not json",
    "wrong shape": json.dumps({"v": 1, "user_id": B.uid}),
    "oversized 2 MB": json.dumps({**val, "answer": "X" * 2_000_000}),
    "answer is a number": json.dumps({**val, "answer": 12}),
    "hits is a string": json.dumps({**val, "hits": "nope"}),
    "future value version": json.dumps({**val, "v": 2}),
    "XSS answer, valid shape": json.dumps({**val, "answer": "<img src=x onerror=alert(1)>"}),
}
for name, raw in cases.items():
    R.set(key, raw, ex=60)
    code, xc, cache, ms, jj = search(B, QB)
    print(f"  {name:28s} HTTP {code} cache={cache} answer={jj.get('answer', '')[:40]!r}")
for name, setter in {
    "wrong type: list": lambda: (R.delete(key), R.rpush(key, "a")),
    "wrong type: hash": lambda: (R.delete(key), R.hset(key, "a", "b")),
}.items():
    setter()
    code, xc, cache, ms, jj = search(B, QB)
    print(f"  {name:28s} HTTP {code} cache={cache}")
R.delete(key)
# Poisoned semantic list
sk = [k for k in R.scan_iter(f"cc:*:qcs:{B.uid}:*")][0]
R.lpush(sk, "garbage", json.dumps({**val, "fp": "x", "emb": "!!!"}), "\x00" * 10)
code, xc, cache, ms, jj = search(B, "When can the deposit be refunded?")
print(f"  poisoned semantic list entries HTTP {code} cache={cache}")
R.delete(sk); R.set(sk, "string at list key")
code, xc, cache, ms, jj = search(B, "When could the deposit be refunded?")
print(f"  wrong type at semantic key   HTTP {code} cache={cache}")
R.delete(sk)
vk = [k for k in R.scan_iter(f"cc:*:qcv:{B.uid}")][0]
R.set(vk, "V" * 500)
code, xc, cache, ms, jj = search(B, QB)
print(f"  500-char version token       HTTP {code} cache={cache} (bypass = breaker tripped)")
R.delete(vk)
