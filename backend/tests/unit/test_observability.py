"""CC-104: request id, access log, secret redaction, JSON logs and the /metrics endpoint."""
import json
import logging
import re

import pytest

from app.core import observability as obs
from app.core.logging import JsonFormatter, SecretRedactingFilter, setup_logging

pytestmark = pytest.mark.unit

HEX32 = re.compile(r"^[0-9a-f]{32}$")


def test_response_gets_a_generated_request_id(client):
    r = client.get("/health")
    assert HEX32.match(r.headers["X-Request-ID"])


def test_each_request_gets_a_different_id(client):
    ids = {client.get("/health").headers["X-Request-ID"] for _ in range(3)}
    assert len(ids) == 3


def test_a_sane_incoming_request_id_is_kept(client):
    r = client.get("/health", headers={"X-Request-ID": "trace-abc_123.x"})
    assert r.headers["X-Request-ID"] == "trace-abc_123.x"


@pytest.mark.parametrize(
    "bad", ["", "a" * 65, "has space", "line\tbreak", "semi;colon", "<script>", "caf\u00e9"]
)
def test_an_unsafe_incoming_request_id_is_replaced(client, bad):
    # latin-1 safe header values only; the middleware must still not echo them.
    try:
        r = client.get("/health", headers={"X-Request-ID": bad})
    except UnicodeEncodeError:
        pytest.skip("client cannot send this header value")
    assert HEX32.match(r.headers["X-Request-ID"])


def test_request_id_is_on_error_responses_too(client):
    r = client.get("/api/does-not-exist")
    assert r.status_code == 404
    assert HEX32.match(r.headers["X-Request-ID"])
    r = client.post("/api/auth/login", json={"nope": 1})
    assert r.status_code == 422
    assert "X-Request-ID" in r.headers


def test_unhandled_error_response_carries_the_request_id(app):
    from fastapi.testclient import TestClient

    @app.get("/__boom_a9")
    def boom():
        raise RuntimeError("secret-internal-detail")

    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.get("/__boom_a9", headers={"X-Request-ID": "boom-req-1"})
    assert r.status_code == 500
    assert r.headers["X-Request-ID"] == "boom-req-1"
    assert "secret-internal-detail" not in r.text


def test_access_log_has_method_path_status_duration_and_request_id(client, caplog):
    with caplog.at_level(logging.INFO, logger="app.access"):
        client.get("/health", headers={"X-Request-ID": "req-log-1"})
    rec = [r for r in caplog.records if r.name == "app.access"][-1]
    msg = rec.getMessage()
    assert "GET" in msg and "/health" in msg and "200" in msg
    assert re.search(r"\d+(\.\d+)?ms", msg)
    assert rec.request_id == "req-log-1"


def test_access_log_never_contains_the_query_string(client, caplog):
    with caplog.at_level(logging.INFO, logger="app.access"):
        client.get("/health?q=patient-john-doe-diagnosis&token=abc123")
    text = " ".join(r.getMessage() for r in caplog.records if r.name == "app.access")
    assert "/health" in text
    assert "john" not in text and "abc123" not in text and "?" not in text


def test_search_query_text_is_not_logged(client, caplog):
    with caplog.at_level(logging.DEBUG):
        client.post("/api/search", json={"query": "UNIQUE-QUERY-TEXT-9931"})
    assert "UNIQUE-QUERY-TEXT-9931" not in caplog.text


# ----- metrics ---------------------------------------------------------------


def test_metrics_endpoint_is_prometheus_text(client):
    client.get("/health")
    r = client.get("/metrics")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/plain")
    assert "# TYPE casecompass_http_requests_total counter" in r.text
    assert 'casecompass_http_requests_total{method="GET",route="/health",status="200"}' in r.text
    assert "casecompass_http_request_duration_seconds_bucket" in r.text
    assert "casecompass_queue_published_total" in r.text


def test_metrics_use_route_templates_not_raw_paths(client):
    client.get("/api/documents/11111111-1111-1111-1111-111111111111")
    client.get("/api/random-scanner-path-1")
    client.get("/api/random-scanner-path-2")
    text = client.get("/metrics").text
    assert "11111111-1111" not in text
    assert "random-scanner-path" not in text
    assert 'route="unmatched"' in text


def test_metrics_contain_no_user_data(client):
    # 422 from validation (no database involved), but the body carries an email and password.
    client.post(
        "/api/auth/login",
        json={"email": "metrics.leak@example.com", "password": "Sup3r-secret-pw!", "x": 1},
        headers={"X-Request-ID": "per-request-id-must-not-be-a-label"},
    )
    text = client.get("/metrics").text
    assert "metrics.leak" not in text and "Sup3r-secret" not in text
    assert "per-request-id" not in text  # request ids are not labels
    assert "user" not in text.lower()  # no per-user labels


def test_metrics_is_not_in_the_openapi_schema(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert "/metrics" not in paths


def test_metrics_can_be_switched_off(monkeypatch, client):
    monkeypatch.setattr(obs.settings, "metrics_enabled", False)
    assert client.get("/metrics").status_code == 404


def test_registry_counts_and_buckets():
    m = obs.Metrics()
    m.observe_request("GET", "/x", 200, 0.004)
    m.observe_request("GET", "/x", 200, 3.0)
    m.observe_request("GET", "/x", 500, 0.2)
    m.queue_published()
    out = m.render()
    assert 'casecompass_http_requests_total{method="GET",route="/x",status="200"} 2' in out
    assert 'casecompass_http_requests_total{method="GET",route="/x",status="500"} 1' in out
    assert 'casecompass_http_request_duration_seconds_bucket{method="GET",route="/x",le="0.005"} 1' in out
    assert 'casecompass_http_request_duration_seconds_bucket{method="GET",route="/x",le="+Inf"} 3' in out
    assert 'casecompass_http_request_duration_seconds_count{method="GET",route="/x"} 3' in out
    assert "casecompass_queue_published_total 1" in out


def test_registry_bounds_the_number_of_series():
    m = obs.Metrics(max_series=5)
    for i in range(50):
        m.observe_request("GET", f"/r{i}", 200, 0.01)
    assert m.render().count("casecompass_http_requests_total{") <= 6  # 5 + overflow bucket


def test_publish_increments_the_queue_counter(monkeypatch):
    import asyncio

    from app.queue.rabbitmq import RabbitMQClient

    class Ch:
        class default_exchange:  # noqa: N801
            @staticmethod
            async def publish(*a, **k):
                return None

        async def declare_queue(self, name, **k):
            class Q:
                pass

            q = Q()
            q.name = name
            return q

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return None

    class Conn:
        def channel(self):
            return Ch()

    c = RabbitMQClient("amqp://x", "q")

    async def fake_connect():
        return Conn()

    monkeypatch.setattr(c, "connect", fake_connect)
    before = obs.metrics.queue_published_total
    asyncio.run(c.publish({"document_id": "1"}))
    assert obs.metrics.queue_published_total == before + 1


# ----- readiness: broker detail ---------------------------------------------


def test_ready_reports_the_broker_without_changing_the_status(client, monkeypatch):
    from app.api.routes import health
    from app.queue.rabbitmq import rabbitmq

    class _Conn:
        def execute(self, *_a):
            return None

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return None

    class _Engine:
        def connect(self):
            return _Conn()

    monkeypatch.setattr(health, "engine", _Engine())
    monkeypatch.setattr(rabbitmq, "_connection", None)
    monkeypatch.setattr(rabbitmq, "_up", False)
    r = client.get("/ready")
    assert r.status_code == 200 and r.json()["rabbitmq"] == "down"

    class _Open:
        is_closed = False

    monkeypatch.setattr(rabbitmq, "_connection", _Open())
    monkeypatch.setattr(rabbitmq, "_up", True)
    r = client.get("/ready")
    assert r.status_code == 200 and r.json()["rabbitmq"] == "up"


# ----- logging ---------------------------------------------------------------


def _record(msg, **extra):
    rec = logging.LogRecord("app.x", logging.INFO, __file__, 1, msg, None, None)
    rec.__dict__.update(extra)
    return rec


@pytest.mark.parametrize(
    "raw, secret",
    [
        ("Authorization: Bearer eyJhbGciOi.payload.sig", "eyJhbGciOi"),
        ("login password=hunter2 failed", "hunter2"),
        ('{"password": "hunter2", "email": "a@b.c"}', "hunter2"),
        ("api_key=sk-abcdef123456", "sk-abcdef123456"),
        ("connecting amqp://user:s3cret@rabbitmq:5672/", "s3cret"),
        ("cookie: access_token=abc.def.ghi; other=1", "abc.def.ghi"),
        ("GEMINI_API_KEY=AIzaSyFAKEKEY0000", "AIzaSyFAKEKEY0000"),
    ],
)
def test_secrets_are_redacted_from_log_lines(raw, secret):
    rec = _record(raw)
    SecretRedactingFilter().filter(rec)
    assert secret not in rec.getMessage()
    assert "***" in rec.getMessage()


def test_redaction_keeps_ordinary_text():
    rec = _record("Ingested document 123: 4 chunks (attempt 1)")
    SecretRedactingFilter().filter(rec)
    assert rec.getMessage() == "Ingested document 123: 4 chunks (attempt 1)"


def test_json_formatter_emits_one_object_with_request_id():
    token = obs.request_id_var.set("req-json-1")
    try:
        rec = _record("hello %s")
        rec.args = ("world",)
        line = JsonFormatter().format(rec)
    finally:
        obs.request_id_var.reset(token)
    data = json.loads(line)
    assert data["message"] == "hello world"
    assert data["level"] == "INFO" and data["logger"] == "app.x"
    assert data["request_id"] == "req-json-1" and "ts" in data
    assert "\n" not in line


def test_json_formatter_includes_a_redacted_traceback():
    try:
        raise ValueError("password=hunter2")
    except ValueError:
        import sys

        rec = logging.LogRecord("app.x", logging.ERROR, __file__, 1, "boom", None, sys.exc_info())
    SecretRedactingFilter().filter(rec)
    line = JsonFormatter().format(rec)
    assert "hunter2" not in line
    assert "ValueError" in json.loads(line)["exc"]


def test_setup_logging_json_and_text(capsys):
    setup_logging("INFO", log_format="json")
    logging.getLogger("t.json").info("a=%s", 1)
    out = capsys.readouterr().out.strip().splitlines()[-1]
    assert json.loads(out)["message"] == "a=1"
    setup_logging("INFO", log_format="text")
    logging.getLogger("t.text").info("plain password=hunter2")
    out = capsys.readouterr().out
    assert "plain" in out and "hunter2" not in out and "[-]" in out
    setup_logging("INFO")  # idempotent, leaves exactly one handler
    assert len(logging.getLogger().handlers) == 1


def test_nginx_does_not_expose_metrics():
    from pathlib import Path

    conf = (Path(__file__).resolve().parents[3] / "frontend" / "nginx.conf").read_text()
    assert "location = /metrics" in conf and "return 404" in conf.split("location = /metrics")[1][:60]
    assert "proxy_pass" not in conf.split("location = /metrics")[1].split("}")[0]
    # the only proxied prefix is /api/, so the API's own /metrics path is unreachable
    assert conf.count("proxy_pass") == 1 and "location /api/" in conf


# ----- CC-104 criterion 3: ingest, rerank and LLM metrics; job id in worker logs ----------


def test_registry_renders_ingest_rerank_and_llm_series():
    m = obs.Metrics()
    m.observe_ingest_job("ingested", 1.2)
    m.observe_ingest_job("failed", 0.3)
    m.observe_rerank(0.04, ok=True)
    m.observe_rerank(0.5, ok=False)
    m.observe_llm(2.0, error=None)
    m.observe_llm(0.1, error="rate_limit")
    out = m.render()
    assert 'casecompass_ingest_jobs_total{outcome="ingested"} 1' in out
    assert 'casecompass_ingest_jobs_total{outcome="failed"} 1' in out
    assert "casecompass_ingest_failures_total 1" in out
    assert "casecompass_ingest_job_duration_seconds_count 2" in out
    assert 'casecompass_ingest_job_duration_seconds_bucket{le="+Inf"} 2' in out
    assert "casecompass_rerank_duration_seconds_count 2" in out
    assert "casecompass_rerank_failures_total 1" in out
    assert "casecompass_llm_request_duration_seconds_count 2" in out
    assert 'casecompass_llm_errors_total{kind="rate_limit"} 1' in out


def test_label_values_for_the_new_series_are_bounded():
    m = obs.Metrics()
    for i in range(50):
        m.observe_ingest_job(f"outcome-{i}", 0.1)
        m.observe_llm(0.1, error=f"kind-{i}")
    out = m.render()
    assert "outcome-1" not in out and "kind-1" not in out
    assert 'outcome="other"' in out and 'kind="other"' in out


def test_rerank_records_latency_and_failure(monkeypatch):
    from app.services import reranker

    before = obs.metrics.rerank_count
    fails = obs.metrics.rerank_failures

    class Model:
        def rerank(self, q, passages, batch_size):
            return [1.0 for _ in passages]

    monkeypatch.setattr(reranker, "_model", lambda: Model())
    assert reranker.rerank("q", ["a", "b"]) == [1.0, 1.0]
    assert obs.metrics.rerank_count == before + 1 and obs.metrics.rerank_failures == fails

    class Broken:
        def rerank(self, *a, **k):
            raise RuntimeError("boom")

    monkeypatch.setattr(reranker, "_model", lambda: Broken())
    assert reranker.rerank("q", ["a"]) is None
    assert obs.metrics.rerank_count == before + 2 and obs.metrics.rerank_failures == fails + 1


def test_llm_generate_records_latency_and_error_kind(monkeypatch):
    from app.services import rag

    class _Msg:
        content = " hi "

    class _Choice:
        message = _Msg()

    class _Resp:
        choices = [_Choice()]

    class _Completions:
        def create(self, **kw):
            return _Resp()

    class _Chat:
        completions = _Completions()

    class _Client:
        chat = _Chat()

    monkeypatch.setattr(rag.settings, "gemini_api_key", "x")
    monkeypatch.setattr(rag, "_get_client", lambda: _Client())
    monkeypatch.setattr(rag.llm_limiter, "hit", lambda key: None)
    before = obs.metrics.llm_count
    assert rag._generate([{"role": "user", "content": "q"}]) == "hi"
    assert obs.metrics.llm_count == before + 1

    class _Boom:
        def create(self, **kw):
            raise rag.APIConnectionError(request=None)

    _Chat.completions = _Boom()
    with pytest.raises(rag.LLMUnavailableError):
        rag._generate([{"role": "user", "content": "q"}])
    assert obs.metrics.llm_count == before + 2
    assert 'casecompass_llm_errors_total{kind="connection"}' in obs.metrics.render()


def test_process_document_records_outcome_and_sets_job_id(monkeypatch):
    import uuid

    from app.workers import ingest_worker as w

    seen = {}

    def fake_claim(db, document_id):
        seen["job"] = obs.job_id_var.get()
        return "skipped"

    class _Ctx:
        def __enter__(self):
            return object()

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(w, "_claim", fake_claim)
    doc_id = uuid.uuid4()
    before = obs.metrics.render().count("ingested")
    assert w.process_document(doc_id, session_factory=lambda: _Ctx()) == "skipped"
    assert seen["job"] == str(doc_id)
    assert obs.job_id_var.get() is None  # reset afterwards
    assert 'casecompass_ingest_jobs_total{outcome="skipped"}' in obs.metrics.render()
    assert before >= 0


def test_job_id_is_in_text_and_json_log_lines():
    token = obs.job_id_var.set("job-123")
    try:
        rec = _record("working")
        rec.request_id = "-"
        assert json.loads(JsonFormatter().format(rec))["job_id"] == "job-123"
        from app.core.logging import _JobIdFilter

        _JobIdFilter().filter(rec)
        assert rec.job == " job=job-123"
    finally:
        obs.job_id_var.reset(token)
    rec2 = _record("none")
    from app.core.logging import _JobIdFilter

    _JobIdFilter().filter(rec2)
    assert rec2.job == ""
    assert "job_id" not in json.loads(JsonFormatter().format(rec2))


def test_worker_metrics_server_serves_only_metrics():
    import urllib.error
    import urllib.request

    from app.workers.metrics_server import start_metrics_server

    obs.metrics.observe_ingest_job("ingested", 0.1)
    server = start_metrics_server("127.0.0.1", 0)
    try:
        port = server.server_address[1]
        body = urllib.request.urlopen(f"http://127.0.0.1:{port}/metrics", timeout=5).read().decode()
        assert "casecompass_ingest_jobs_total" in body
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/other", timeout=5)
        assert exc.value.code == 404
    finally:
        server.shutdown()
        server.server_close()


def test_worker_metrics_port_defaults_off():
    from app.core.config import Settings

    assert Settings(_env_file=None).worker_metrics_port == 0


def test_compose_does_not_publish_the_worker_metrics_port():
    from pathlib import Path

    compose = (Path(__file__).resolve().parents[3] / "docker-compose.yml").read_text()
    worker = compose.split("  worker:")[1].split("\n  frontend:")[0]
    assert "WORKER_METRICS_PORT" in worker
    assert "ports:" not in worker
