"""End-to-end smoke without Docker (CC-044), against a stub LLM, or with --live the real LLM.

Starts the pieces itself (stub OpenAI-compatible LLM from ci/fake_llm.py, `alembic upgrade head`,
uvicorn, the ingest worker) and needs only reachable Postgres (with pgvector), Redis and RabbitMQ.
Every step asserts; the first failure exits non-zero. Steps:

1. migrate (alembic upgrade head) and start API, worker, stub LLM; wait for /ready
2. register + log in two users
3. upload every `samples/*.pdf` as user A; the status goes pending/processing -> ready
4. worker crash mid-ingest (CC-022): kill -9 the worker while a document is `processing`, start a
   new one, and the sweeper must bring the document to `ready` (skip with --no-restart)
5. search as A: answer from the stub LLM, citations (hits) point at the uploaded PDF and the
   HELD paragraph is among them
6. search as B (no documents): "I could not find that in your documents.", no hits; B cannot read
   A's document (404)
7. unauthenticated search is refused

`--live` (D14): the stub LLM is not started and the API talks to the real endpoint (the app's default
`GEMINI_BASE_URL`). No real key is needed or read: the app gets the dummy `LIVE_DUMMY_KEY` and the
network layer around the sandbox adds the real credential for generativelanguage.googleapis.com
(the "network secret" mechanism); on a machine without that, export nothing and the calls fail 401/503.
The worker-kill step is skipped (it needs no LLM), the stub-text assertions are replaced by checks that
hold for any model (`live_answer_problems`): a real `[n]` citation of a returned passage, no stub text,
only the user's own passages, and a question the documents cannot answer gets the standard
"could not find" sentence (that is the answer post-check `rag.check_answer` at work). It makes
three real answer calls (two in-corpus questions, one out-of-corpus) plus one repeat that must be a cache hit; a run does at most about 6 calls with the one retry.

Process hygiene (T-D1-2): the script refuses to start when the API or stub-LLM port is already
listening (a stale server would make a run pass against old code); SIGINT and SIGTERM stop every
child it started; the API process must still be alive after `/ready`. Cleanup (T-D1-3): on every
exit the users it registered are deleted (their documents and chunks cascade), the Redis keys under
its own APP_ENV prefix are removed, and the log directory is deleted on success and kept on failure.

Configuration (environment, defaults for a local dev machine):
    E2E_DATABASE_URL   default postgresql+psycopg://postgres:postgres@localhost:5432/case_compass_e2e
                       (database is created if missing; the pgvector extension comes from migrations)
    E2E_REDIS_URL      default redis://localhost:6379/9
    E2E_RABBITMQ_URL   default amqp://guest:guest@localhost:5672/
    E2E_API_PORT       default 18000      E2E_LLM_PORT  default 18080
Run it via `scripts/e2e.sh`. Secrets are not needed; the stub LLM key is a made-up string.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
DB_URL = os.environ.get(
    "E2E_DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/case_compass_e2e"
)
REDIS_URL = os.environ.get("E2E_REDIS_URL", "redis://localhost:6379/9")
RABBIT_URL = os.environ.get("E2E_RABBITMQ_URL", "amqp://guest:guest@localhost:5672/")
API_PORT = int(os.environ.get("E2E_API_PORT", "18000"))
LLM_PORT = int(os.environ.get("E2E_LLM_PORT", "18080"))
ORIGIN = "http://localhost:5173"  # in the default CORS_ORIGINS (CSRF check)
BASE = f"http://127.0.0.1:{API_PORT}"
PASSWORD = "correct-horse-battery"
NOT_FOUND = "I could not find that in your documents."

LIVE_DUMMY_KEY = "live-key-injected-by-the-network-proxy"  # never a real key
CONFLICT = "I could not verify an answer against your documents"  # prefix of rag.CONFLICT_ANSWER

RUN_ENV = "e2e" + uuid.uuid4().hex[:8]  # APP_ENV: its own Redis key prefix `cc:<RUN_ENV>:`
STOP_TIMEOUT = 15  # seconds a child gets after SIGTERM before it is killed
procs: dict[str, subprocess.Popen] = {}
user_ids: list[str] = []
logdir = Path(tempfile.mkdtemp(prefix="cc-e2e-"))


def step(msg: str) -> None:
    print(f"\n== {msg}", flush=True)


def check(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)
    print(f"   ok: {msg}", flush=True)


def app_env(live: bool = False) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GEMINI_", "HF_TOKEN"))}
    env.update(
        APP_ENV=RUN_ENV,
        JWT_SECRET_KEY="e2e-only-" + "x" * 40,
        DATABASE_URL=DB_URL,
        REDIS_URL=REDIS_URL,
        RABBITMQ_URL=RABBIT_URL,
        RABBITMQ_INGEST_QUEUE=f"cc.e2e.{API_PORT}",
        LOGIN_RATE_LIMIT_PER_MINUTE="0",
        REGISTER_RATE_LIMIT_PER_MINUTE="0",
        SEARCH_RATE_LIMIT_PER_MINUTE="0",
        LLM_REQUESTS_PER_MINUTE="0",
        WORKER_HEARTBEAT_FILE=str(logdir / "worker.heartbeat"),
        # Short timers so a killed worker's document is recovered within the test.
        PROCESSING_TIMEOUT_SECONDS="8",
        PENDING_REQUEUE_AFTER_SECONDS="8",
        INGEST_SWEEP_INTERVAL_SECONDS="3",
        LOG_LEVEL="INFO",
    )
    if live:
        # Real endpoint (the default base URL), dummy key (the proxy injects the real one), one retry.
        env.update(GEMINI_API_KEY=LIVE_DUMMY_KEY, LLM_MAX_RETRIES="1")
    else:
        env.update(GEMINI_API_KEY="e2e-stub-key", GEMINI_BASE_URL=f"http://127.0.0.1:{LLM_PORT}/v1/",
                   LLM_MAX_RETRIES="0")
    return env


def live_answer_problems(body: dict, doc_ids: set[str], must_answer: bool) -> list[str]:
    """What is wrong with a search response from a REAL model (empty list = fine).

    must_answer: the question is answerable from the documents, so the response must be a real
    answer. Otherwise it must be the standard "could not find" sentence (no invented answer).
    """
    answer, hits = body.get("answer", ""), body.get("hits", [])
    problems = []
    if "FAKE-LLM-ANSWER" in answer:
        problems.append("answer is the stub text, not from the real model")
    if not all(h.get("document_id") in doc_ids for h in hits):
        problems.append("a hit is not one of the user's own documents")
    if must_answer:
        if answer == NOT_FOUND or answer.startswith(CONFLICT):
            problems.append(f"question was not answered (post-check sentence): {answer[:80]!r}")
        else:
            cited = {int(n) for n in re.findall(r"\[(\d+)", answer)}
            if not any(1 <= n <= len(hits) for n in cited):
                problems.append("citation missing: no [n] marker pointing at a returned passage")
    elif answer != NOT_FOUND:
        problems.append(f"out-of-corpus question got an answer instead of {NOT_FOUND!r}: {answer[:80]!r}")
    return problems


def spawn(name: str, cmd: list[str], cwd: Path, env: dict[str, str]) -> subprocess.Popen:
    with open(logdir / f"{name}.log", "ab") as log:  # the child keeps its own copy of the fd
        p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT)
    procs[name] = p
    return p


def stop_all() -> None:
    for p in procs.values():
        if p.poll() is None:
            p.send_signal(signal.SIGTERM)
    for p in procs.values():
        try:
            p.wait(timeout=STOP_TIMEOUT)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()


def port_in_use(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def cleanup_data() -> None:
    """Delete what this run created in Postgres (users cascade to documents and chunks) and Redis."""
    try:
        import psycopg
        from sqlalchemy.engine import make_url

        url = make_url(DB_URL).set(drivername="postgresql")
        if user_ids:
            with psycopg.connect(url.render_as_string(hide_password=False), autocommit=True) as c:
                c.execute("DELETE FROM users WHERE id = ANY(%s::uuid[])", (user_ids,))
    except Exception as exc:  # noqa: BLE001 - cleanup must not hide the real result
        print(f"cleanup: could not delete test users: {exc!r}", file=sys.stderr)
    try:
        import redis

        r = redis.Redis.from_url(REDIS_URL)
        for key in r.scan_iter(f"cc:{RUN_ENV}:*"):
            r.delete(key)
    except Exception as exc:  # noqa: BLE001
        print(f"cleanup: could not delete Redis keys: {exc!r}", file=sys.stderr)


def ensure_database() -> None:
    import psycopg
    from sqlalchemy.engine import make_url

    url = make_url(DB_URL)
    admin = url.set(database="postgres", drivername="postgresql")
    with psycopg.connect(admin.render_as_string(hide_password=False), autocommit=True) as c:
        exists = c.execute("SELECT 1 FROM pg_database WHERE datname=%s", (url.database,)).fetchone()
        if not exists:
            c.execute(f'CREATE DATABASE "{url.database}"')
            print(f"   created database {url.database}")


LIVE = False  # set from --live in main()


def start_worker() -> subprocess.Popen:
    return spawn("worker", [sys.executable, "-m", "app.workers.ingest_worker"], BACKEND, app_env(LIVE))


def wait_ready(timeout: float = 120) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if httpx.get(f"{BASE}/ready", timeout=3).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        if procs["api"].poll() is not None:
            raise AssertionError(f"API exited early, see {logdir}/api.log")
        time.sleep(1)
    raise AssertionError(f"/ready did not return 200 within {timeout}s, see {logdir}/api.log")


def new_user(label: str) -> httpx.Client:
    email = f"e2e-{label}-{uuid.uuid4().hex[:8]}@example.com"
    c = httpx.Client(base_url=BASE, headers={"Origin": ORIGIN}, timeout=60)
    r = c.post("/api/auth/register", json={"email": email, "password": PASSWORD, "full_name": label})
    check(r.status_code == 201, f"register {label} -> 201 (got {r.status_code} {r.text[:120]})")
    user_ids.append(r.json()["id"])
    r = c.post("/api/auth/login", data={"username": email, "password": PASSWORD})
    check(r.status_code == 200, f"login {label} -> 200 (got {r.status_code})")
    return c


def status_of(c: httpx.Client, doc_id: str) -> str:
    return c.get(f"/api/documents/{doc_id}").json()["status"]


def wait_status(c: httpx.Client, doc_id: str, want: str, timeout: float = 120) -> None:
    deadline, last = time.time() + timeout, ""
    while time.time() < deadline:
        last = status_of(c, doc_id)
        if last == want:
            return
        if last == "failed":
            break
        time.sleep(0.5)
    raise AssertionError(f"document {doc_id} status {last!r}, wanted {want!r}")


def upload(c: httpx.Client, pdf: Path, title: str) -> str:
    r = c.post(
        "/api/documents/upload",
        data={"title": title, "case_id": "E2E-1"},
        files={"file": (pdf.name, pdf.read_bytes(), "application/pdf")},
    )
    check(r.status_code == 201, f"upload {pdf.name} -> 201 (got {r.status_code} {r.text[:160]})")
    return r.json()["id"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-restart", action="store_true", help="skip the worker-crash step")
    ap.add_argument("--live", action="store_true",
                    help="use the real LLM endpoint (dummy key, the network layer injects the real one)")
    args = ap.parse_args()
    global LIVE
    LIVE = args.live
    if LIVE:
        args.no_restart = True  # the kill step needs no LLM; it is covered by the stub run
    pdfs = sorted((ROOT / "samples").glob("*.pdf"))
    check(bool(pdfs), f"found {len(pdfs)} sample PDF(s)")
    print(f"logs: {logdir}")
    busy = [p for p in ((API_PORT,) if LIVE else (API_PORT, LLM_PORT)) if port_in_use(p)]
    if busy:
        raise SystemExit(f"port(s) {busy} already listening: a stale server would be tested instead "
                         "of this code. Stop it or set E2E_API_PORT / E2E_LLM_PORT.")

    step("1. start " + ("(no stub: real LLM endpoint)" if LIVE else "stub LLM") + ", migrate, start API and worker")
    env = app_env(LIVE)
    ensure_database()
    if not LIVE:
        spawn("llm", [sys.executable, str(ROOT / "ci" / "fake_llm.py")], ROOT,
              {**env, "FAKE_LLM_HOST": "127.0.0.1", "FAKE_LLM_PORT": str(LLM_PORT)})
    r = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, env=env,
                       capture_output=True, text=True)
    check(r.returncode == 0, "alembic upgrade head" + ("" if r.returncode == 0 else r.stderr[-400:]))
    spawn("api", [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                  "--port", str(API_PORT)], BACKEND, env)
    start_worker()
    wait_ready()
    check(procs["api"].poll() is None, "/ready returned 200 and our API process is still alive")

    step("2. register and log in two users")
    a, b = new_user("user-a"), new_user("user-b")

    step("3. upload samples/*.pdf as user A and wait for ready")
    doc_ids = [upload(a, p, p.stem) for p in pdfs]
    for d in doc_ids:
        wait_status(a, d, "ready")
    check(True, f"{len(doc_ids)} document(s) reached ready")
    detail = a.get(f"/api/documents/{doc_ids[0]}").json()
    check(detail["chunk_count"] > 0, f"chunk_count {detail['chunk_count']} > 0")

    if not args.no_restart:
        step("4. worker killed mid-ingest, new worker recovers the document (CC-022)")
        text = " ".join(f"Clause {i}: the contractor shall pay liquidated damages for delay." * 3
                        for i in range(1500))
        r = a.post("/api/documents", json={"title": "big", "case_id": "E2E-2", "raw_text": text})
        check(r.status_code == 201, f"paste big text -> 201 (got {r.status_code})")
        big = r.json()["id"]
        deadline = time.time() + 60
        while time.time() < deadline and status_of(a, big) != "processing":
            time.sleep(0.1)
        check(status_of(a, big) == "processing", "document is `processing`")
        procs["worker"].kill()
        procs["worker"].wait()
        check(True, "worker killed with SIGKILL")
        check(status_of(a, big) != "ready", "document did not finish before the kill")
        start_worker()
        wait_status(a, big, "ready", timeout=150)
        check(True, "new worker (sweeper) brought the document to `ready`")
        chunks = a.get(f"/api/documents/{big}").json()["chunk_count"]
        check(chunks > 0, f"chunk_count {chunks} > 0 after recovery")
        a.delete(f"/api/documents/{big}")

    step("5. search as user A: answer and citations")
    q = "Did the COVID-19 pandemic excuse the whole delay in handing over possession?"
    r = a.post("/api/search", json={"query": q, "top_k": 5})
    check(r.status_code == 200, f"search -> 200 (got {r.status_code} {r.text[:160]})")
    body = r.json()
    if LIVE:
        print(f"   live answer: {body['answer']!r}")
        problems = live_answer_problems(body, set(doc_ids), must_answer=True)
        check(not problems, "real answer cites a returned passage, own documents only" + (f" ({problems})" if problems else ""))
    else:
        check(body["answer"].startswith("FAKE-LLM-ANSWER"), "answer came from the stub LLM")
    check(len(body["hits"]) > 0, f"{len(body['hits'])} citation hit(s)")
    check(all(h["document_id"] in doc_ids for h in body["hits"]), "every hit is user A's document")
    flat = [" ".join(h["content"].split()) for h in body["hits"]]  # PDF line breaks -> spaces
    check(any("force majeure" in t and "6 months" in t and "no more" in t for t in flat),
          "the HELD paragraph (force majeure, 6 months, no more) is among the hits")

    if LIVE:
        step("5b. live: second in-corpus question, out-of-corpus question, cache hit")
        q2 = "What interest rate did the court order for the remaining delay, and from which date does it run?"
        r2 = a.post("/api/search", json={"query": q2, "top_k": 5})
        check(r2.status_code == 200, f"second question -> 200 (got {r2.status_code} {r2.text[:160]})")
        print(f"   live answer 2: {r2.json()['answer']!r}")
        # A figure question: the answer post-check keeps the answer only if its figures and dates are
        # stated by a cited passage (9% per annum, 26 September 2020).
        p2 = live_answer_problems(r2.json(), set(doc_ids), must_answer=True)
        check(not p2, "second answer cites a returned passage, own documents only" + (f" ({p2})" if p2 else ""))
        check("9" in r2.json()["answer"], "second answer states the 9% rate of the judgment")
        q3 = "What is the penalty for tax evasion under the Income Tax Act?"
        r3 = a.post("/api/search", json={"query": q3, "top_k": 5})
        check(r3.status_code == 200, f"out-of-corpus question -> 200 (got {r3.status_code})")
        print(f"   live answer 3 (out of corpus): {r3.json()['answer']!r}")
        p3 = live_answer_problems(r3.json(), set(doc_ids), must_answer=False)
        check(not p3, "out-of-corpus question gets the standard 'could not find' sentence" + (f" ({p3})" if p3 else ""))
        r4 = a.post("/api/search", json={"query": q, "top_k": 5})
        check(r4.status_code == 200 and r4.json()["answer"] == body["answer"],
              "repeating the first question returns the same answer (query cache, no new LLM call)")

    step("6. user B cannot see user A's data")
    r = b.post("/api/search", json={"query": q, "top_k": 5})
    check(r.status_code == 200, "search as B -> 200")
    check(r.json()["answer"] == NOT_FOUND, f"B's answer is {NOT_FOUND!r}")
    check(r.json()["hits"] == [], "B gets no hits")
    check(b.get(f"/api/documents/{doc_ids[0]}").status_code == 404, "B reading A's document -> 404")
    check(b.get("/api/documents").json() == [], "B's document list is empty")

    step("7. unauthenticated search is refused")
    r = httpx.post(f"{BASE}/api/search", json={"query": q}, headers={"Origin": ORIGIN})
    check(r.status_code == 401, f"no login -> 401 (got {r.status_code})")
    print("\nE2E OK")


def _raise_on_signal(signum: int, _frame) -> None:
    raise KeyboardInterrupt(f"signal {signum}")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _raise_on_signal)
    signal.signal(signal.SIGINT, _raise_on_signal)
    failed = True
    try:
        main()
        failed = False
    except (Exception, KeyboardInterrupt, SystemExit) as exc:  # noqa: BLE001 - report and fail
        print(f"\nE2E FAILED: {exc!r}\nlogs kept in {logdir}", file=sys.stderr)
    finally:
        stop_all()
        cleanup_data()
        if not failed:
            shutil.rmtree(logdir, ignore_errors=True)
        elif not any(logdir.iterdir()):
            logdir.rmdir()
    sys.exit(1 if failed else 0)
