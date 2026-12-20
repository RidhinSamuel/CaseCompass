"""Tester (B1): direct checks of the cache and limiter against a real Redis on port 6391 (FLUSHDB!):
poisoned version key, wrong key types, semantic entries past their TTL, TTL of every key, SCRIPT FLUSH."""
import os, time, uuid, logging, json
os.environ.setdefault("APP_ENV","test"); os.environ.setdefault("JWT_SECRET_KEY","x")
os.environ["REDIS_URL"]="redis://localhost:6391/0"
import redis
from app.core.config import settings
from app.core.redis_client import RedisGate, redis_gate
from app.core.rate_limit import SlidingWindowLimiter
from app.services.cache import QueryCache
from app.schemas.document import SearchHit, SearchResponse
logging.basicConfig(level=logging.INFO, format="LOG %(levelname)s %(name)s: %(message)s")
r = redis.Redis(port=6391, decode_responses=True); r.flushdb()
def resp(ans="Nine percent [1]."):
    return SearchResponse(query="q", answer=ans, hits=[SearchHit(chunk_id=uuid.uuid4(), document_id=uuid.uuid4(), document_title="J", content="nine percent", score=0.9, case_id=None, chunk_index=0)])
gate = RedisGate(); qc = QueryCache(gate); lim = SlidingWindowLimiter(3, 60, name="t", gate=gate)
u = str(uuid.uuid4())
print("== A: poisoned version key (too long) ==")
r.set(f"cc:test:qcv:{u}", "x"*100)
ctx = qc.begin(u, None, "q", 5); print("ctx", ctx)
print("breaker open?", gate._down_until > time.monotonic(), "| limiter now uses redis?", lim._shared("k", record=False)[0])
time.sleep(settings.redis_cooldown_seconds + 0.1)
print("== B: wrong type at semantic key ==")
r.delete(f"cc:test:qcv:{u}")
ctx = qc.begin(u, None, "q", 5)
r.hset(ctx.semantic_key, "a", "b")
print("semantic:", qc.get_semantic(ctx, [0.1]*384))
print("breaker open?", gate._down_until > time.monotonic(), "| limiter uses redis?", lim._shared("k", record=False)[0])
time.sleep(settings.redis_cooldown_seconds + 0.1)
print("== C: wrong type at rate-limit key ==")
r.set(lim._redis_key("victim"), "str")
print("hit:", lim.hit("victim"), "breaker open?", gate._down_until > time.monotonic())
time.sleep(settings.redis_cooldown_seconds + 0.1)
r.delete(lim._redis_key("victim"))
print("== D: semantic entries outlive the TTL ==")
settings.query_cache_ttl_seconds = 3
r.delete(f"cc:test:qcv:{u}"); ctx = qc.begin(u, None, "old question", 5)
v = [1.0]+[0.0]*383
qc.store(ctx, resp("OLD ANSWER"), v)
for i in range(3):
    time.sleep(2)
    c2 = qc.begin(u, None, f"other question {i}", 5); qc.store(c2, resp(f"A{i}"), [0.0,1.0]+[0.0]*382)
c3 = qc.begin(u, None, "old question", 5)
print("after 6s, exact:", qc.get_exact(c3), "| semantic for the old question:", (qc.get_semantic(c3, v) or SearchResponse(query="",answer="none",hits=[])).answer)
settings.query_cache_ttl_seconds = 3600
print("== E: TTL of every key ==")
lim.hit("someone"); qc.record("hit")
for k in sorted(r.keys("*")):
    print(r.type(k), k[:60], "TTL", r.ttl(k))
print("== F: Redis restart wipes scripts (NOSCRIPT) ==")
r.script_flush(); print("hit after SCRIPT FLUSH:", lim.hit("someone2"), "used redis:", lim._shared("someone2", False)[0])
