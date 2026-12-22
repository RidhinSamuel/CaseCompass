"""R3: after a storm against limit 6 (50 hits, 10 threads), how many members does Redis hold (refund of
refused hits), and does hit_all leave consistent counts across two limiters? Prints histogram of zcard."""
import sys, uuid, collections, os
from concurrent.futures import ThreadPoolExecutor
import redis
from app.core.rate_limit import SlidingWindowLimiter, hit_all
from app.core.redis_client import redis_gate
from app.core import rate_limit as rl

rounds = int(sys.argv[1]); url = os.environ["REDIS_URL"]
direct = redis.Redis.from_url(os.environ["DIRECT_REDIS_URL"])
card = collections.Counter(); allowed = collections.Counter(); card2 = collections.Counter(); neg = 0
for i in range(rounds):
    redis_gate.reset()
    n = "r3" + uuid.uuid4().hex[:8]
    lim = SlidingWindowLimiter(6, 60, name=n)
    with ThreadPoolExecutor(10) as pool:
        res = list(pool.map(lambda _: lim.hit("llm") is None, range(50)))
    allowed[sum(res)] += 1
    keys = direct.keys(f"*rl:{n}:*")
    card[sum(direct.zcard(k) for k in keys)] += 1
    # hit_all with a tight and a loose limiter
    a = SlidingWindowLimiter(3, 60, name=n + "a"); b = SlidingWindowLimiter(100, 60, name=n + "b")
    with ThreadPoolExecutor(10) as pool:
        r2 = list(pool.map(lambda _: hit_all([a, b], "u")[0] if False else (hit_all([a, b], "u") is None), range(30)))
    ca = sum(direct.zcard(k) for k in direct.keys(f"*rl:{n}a:*")); cb = sum(direct.zcard(k) for k in direct.keys(f"*rl:{n}b:*"))
    card2[(sum(r2), ca, cb)] += 1
print("allowed", dict(sorted(allowed.items())))
print("redis zcard after storm (limit 6)", dict(sorted(card.items())))
print("hit_all (allowed, zcard a(limit 3), zcard b(limit 100))", dict(sorted(card2.items())))
