"""Shared fixtures for the DB-backed security suites (CC-120, CC-121, CC-123, CC-125).

These suites go through the real HTTP routes against real Postgres. Only the outside world is
replaced: the embedder (a deterministic bag-of-words vector), the LLM (a recording fake), the
RabbitMQ publish, and the cross-encoder (off). Everything else - auth, SQL, ownership checks,
rate limiters - is the production code.

They are marked `security` and `functional` and skip unless `RUN_FUNCTIONAL_TESTS=1`, so the
no-database `pytest -m security` step in CI still runs only the mock-LLM suites.
"""
import hashlib
import math
import os
import re
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.api.routes import auth as auth_route
from app.api.routes import documents as documents_route
from app.api.routes import search as search_route
from app.core.config import settings
from app.db.session import SessionLocal
from app.models.user import User
from app.services import rag
from app.workers import ingest_worker as worker

needs_db = pytest.mark.skipif(
    os.getenv("RUN_FUNCTIONAL_TESTS") != "1",
    reason="Set RUN_FUNCTIONAL_TESTS=1 with a live Postgres to run.",
)
db_security = [pytest.mark.security, pytest.mark.functional, needs_db]

DIM = 384
PASSWORD = "supersecret"


def embed(text: str) -> list[float]:
    """Deterministic bag-of-words embedding: similar wording gives a similar vector."""
    vec = [0.0] * DIM
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        vec[int(hashlib.sha256(word.encode()).hexdigest(), 16) % DIM] += 1.0
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


class FakeLLM:
    """Replaces `rag._generate`; records every call."""

    def __init__(self) -> None:
        self.calls: list[list[dict[str, str]]] = []

    def __call__(self, messages):
        self.calls.append(messages)
        return "fake answer [1]"


def reset_limiters() -> None:
    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter,
                auth_route.register_limiter, search_route.per_minute_limiter,
                search_route.per_day_limiter, rag.llm_limiter):
        lim.reset()


class World:
    """Users, documents and searches through the real API."""

    def __init__(self, app, llm: FakeLLM, published: list) -> None:
        self.app = app
        self.llm = llm
        self.published = published
        self.emails: list[str] = []

    def new_client(self) -> TestClient:
        return TestClient(self.app, raise_server_exceptions=False)

    def new_user(self, tag: str = "sec"):
        """Register and log in; returns (client, auth headers, user id, email). The cookie
        jar is emptied so every request is authenticated by its Bearer header alone."""
        reset_limiters()
        client = self.new_client()
        email = f"{tag}-{uuid.uuid4().hex}@example.com"
        self.emails.append(email)
        r = client.post("/api/auth/register", json={"email": email, "password": PASSWORD})
        assert r.status_code == 201, r.text
        login = client.post("/api/auth/login", data={"username": email, "password": PASSWORD})
        assert login.status_code == 200, login.text
        client.cookies.clear()
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        return client, headers, uuid.UUID(r.json()["id"]), email

    def add_document(self, client, headers, text, *, case_id="CASE-1", title="Doc", ingest=True):
        r = client.post("/api/documents", headers=headers,
                        json={"title": title, "raw_text": text, "case_id": case_id})
        assert r.status_code == 201, r.text
        doc_id = r.json()["id"]
        if ingest:
            assert worker.process_document(uuid.UUID(doc_id)) == "ingested"
        return doc_id

    def search(self, client, headers, query, **extra):
        return client.post("/api/search", headers=headers, json={"query": query, **extra})


@pytest.fixture()
def world(app, monkeypatch):
    monkeypatch.setattr(settings, "rerank_enabled", False)
    monkeypatch.setattr(settings, "gemini_api_key", "fake")
    # Generous limits by default; the rate-limit suite sets its own.
    for lim in (search_route.per_minute_limiter, search_route.per_day_limiter, rag.llm_limiter):
        monkeypatch.setattr(lim, "limit", 0)
    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter,
                auth_route.register_limiter):
        monkeypatch.setattr(lim, "limit", 1000)
    llm = FakeLLM()
    monkeypatch.setattr(rag, "_generate", llm)
    monkeypatch.setattr(rag, "embed_query", embed)
    monkeypatch.setattr(search_route, "embed_query", embed)
    monkeypatch.setattr(worker, "embed_texts", lambda texts: [embed(t) for t in texts])
    monkeypatch.setattr(worker, "chunk_text", lambda text: [p for p in text.split("\n\n") if p])
    published: list = []

    async def fake_publish(msg):
        published.append(msg)

    monkeypatch.setattr(documents_route.rabbitmq, "publish", fake_publish)
    w = World(app, llm, published)
    yield w
    reset_limiters()
    with SessionLocal() as db:
        db.execute(delete(User).where(User.email.in_(w.emails)))
        db.commit()
