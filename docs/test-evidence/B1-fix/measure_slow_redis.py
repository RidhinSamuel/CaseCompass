"""B1 fix (T-B1-6): latency of the search route with a slow Redis, in process.

The route, the query cache, the circuit breaker and the shared rate limiters are the real code
talking to a real Redis (through delay_proxy.py, which delays every reply). Only the expensive
search itself is a stand-in: `answer_question` sleeps SEARCH_MS (default 120 ms, about what the
tester measured for a miss without Redis) and `embed_query` is a stub. The user row is a stub
too. So the numbers show what the cache layer adds, not what the models cost.

Usage (from backend/, a Redis on REDIS_PORT, default 6392):
    uv run python ../docs/test-evidence/B1-fix/measure_slow_redis.py DELAY_MS [BUDGET_MS]
DELAY_MS = 0 measures Redis without delay; -1 measures with REDIS_URL empty (no Redis at all).
"""
import json
import os
import statistics
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret")
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend"))

import httpx  # noqa: E402
import uvicorn  # noqa: E402

from app.api.deps import get_current_user  # noqa: E402
from app.api.routes import search as search_route  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.core.redis_client import redis_gate  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.queue.rabbitmq import rabbitmq  # noqa: E402

DELAY = float(sys.argv[1])
BUDGET = int(sys.argv[2]) if len(sys.argv) > 2 else settings.query_cache_budget_ms
SEARCH_MS = float(os.environ.get("SEARCH_MS", "120"))
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6392"))
PROXY_PORT = 6399
N = 20

proxy = None
if DELAY >= 0:
    proxy = subprocess.Popen([sys.executable, str(Path(__file__).with_name("delay_proxy.py")),
                              str(PROXY_PORT), str(REDIS_PORT), str(DELAY)])
    time.sleep(0.5)
    settings.redis_url = f"redis://127.0.0.1:{PROXY_PORT}/0"
else:
    settings.redis_url = ""
settings.query_cache_budget_ms = BUDGET
redis_gate.reset()


async def _noop(*_a, **_k):
    return None


rabbitmq.connect = _noop
rabbitmq.close = _noop
user = SimpleNamespace(id=uuid.uuid4(), docs_version=0)


def fake_answer(_db, *, user_id, query, case_id=None, top_k=5, query_vec=None):
    time.sleep(SEARCH_MS / 1000)
    from tests.redis_support import make_hit

    return search_route.SearchResponse(query=query, answer=f"Answer: {query}", hits=[make_hit()])


search_route.answer_question = fake_answer
search_route.embed_query = lambda _t: [0.0] * settings.embedding_dim
search_route._has_unfinished_documents = lambda *_a, **_k: False
search_route.per_minute_limiter.limit = 100000  # real limiter (Redis round trips), never refuses
search_route.per_day_limiter.limit = 100000

app = create_app()
app.dependency_overrides[get_current_user] = lambda: user
app.dependency_overrides[get_db] = lambda: None
server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=18099, log_level="warning"))
threading.Thread(target=server.run, daemon=True).start()
for _ in range(100):
    if server.started:
        break
    time.sleep(0.1)
rows = {"miss": [], "hit": []}
labels = []
with httpx.Client(base_url="http://127.0.0.1:18099", timeout=30) as client:
    for i in range(N):
        q = f"question {uuid.uuid4().hex}"
        for kind in ("miss", "hit"):
            t = time.perf_counter()
            r = client.post("/api/search", json={"query": q})
            rows[kind].append((time.perf_counter() - t) * 1000)
            labels.append(r.headers["X-Cache"])
            assert r.status_code == 200
    time.sleep(0.5)  # let the last background counter write finish
server.should_exit = True
if proxy:
    proxy.kill()


def stat(v):
    s = sorted(v)
    return {"median_ms": round(statistics.median(s), 1), "p95_ms": round(s[int(0.95 * len(s)) - 1], 1)}


out = {
    "redis_reply_delay_ms": None if DELAY < 0 else DELAY, "budget_ms": BUDGET, "n_each": N,
    "search_stand_in_ms": SEARCH_MS, "miss": stat(rows["miss"]), "hit": stat(rows["hit"]),
    "x_cache_values": {k: labels.count(k) for k in sorted(set(labels))},
}
print(json.dumps(out))
