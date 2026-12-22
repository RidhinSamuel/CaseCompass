"""T-D8-1 outside pytest: 50 parallel hits (10 threads) on a SlidingWindowLimiter(limit=6, name=...) shared
through a real Redis (optionally behind delay_proxy.py), repeated; prints how many hits were allowed per round.
Usage: REDIS_URL=redis://localhost:16392/8 python flake_limiter.py ROUNDS"""
import sys, uuid, collections
from concurrent.futures import ThreadPoolExecutor
from app.core.rate_limit import SlidingWindowLimiter
from app.core.redis_client import redis_gate

rounds = int(sys.argv[1])
hist = collections.Counter()
for i in range(rounds):
    redis_gate.reset()
    lim = SlidingWindowLimiter(6, 60, name="td8" + uuid.uuid4().hex[:8])
    with ThreadPoolExecutor(10) as pool:
        res = list(pool.map(lambda _: lim.hit("llm") is None, range(50)))
    hist[sum(res)] += 1
print("allowed-per-round histogram (limit 6):", dict(sorted(hist.items())), "rounds", rounds)
