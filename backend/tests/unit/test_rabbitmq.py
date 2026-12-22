"""RabbitMQ client behaviour with fake aio-pika objects (no broker needed).

Covers CC-024 (durable publish, idempotent connect, prefetch) and CC-023
(retry with backoff, dead-letter queue, poison messages, graceful shutdown).
Real broker redelivery is NOT covered here; see docs/architecture.md ("Ingestion reliability") for what was verified.
"""
import asyncio
import json

import aio_pika
import pytest

from app.queue import rabbitmq as rmq
from app.queue.rabbitmq import RabbitMQClient, TransientError

pytestmark = pytest.mark.unit

QUEUE = "q.ingest"


class FakeExchange:
    def __init__(self):
        self.published = []  # (routing_key, message)

    async def publish(self, message, routing_key):
        self.published.append((routing_key, message))


class FakeQueue:
    def __init__(self, name, messages=()):
        self.name = name
        self.messages = list(messages)

    def iterator(self):
        return FakeIterator(self.messages)


class FakeIterator:
    def __init__(self, messages):
        self._messages = list(messages)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self._messages:
            return self._messages.pop(0)
        await asyncio.sleep(3600)  # idle queue: wait until cancelled
        raise StopAsyncIteration


class FakeChannel:
    def __init__(self, messages=()):
        self.default_exchange = FakeExchange()
        self.declared = []  # (name, kwargs)
        self.qos = None
        self._messages = messages
        self.closed = False

    async def set_qos(self, prefetch_count):
        self.qos = prefetch_count

    async def declare_queue(self, name, **kwargs):
        self.declared.append((name, kwargs))
        return FakeQueue(name, self._messages if name == QUEUE else ())

    async def close(self):
        self.closed = True

    def __await__(self):  # aio-pika's channel() is both awaitable and a context manager
        async def _self():
            return self

        return _self().__await__()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class _Callbacks:
    def add(self, fn, weak=False):
        pass


class FakeConnection:
    is_closed = False

    def __init__(self, channel):
        self._channel = channel
        self.close_callbacks = _Callbacks()
        self.reconnect_callbacks = _Callbacks()

    def channel(self):
        return self._channel


class FakeMessage:
    def __init__(self, body, headers=None):
        self.body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.headers = headers or {}
        self.acked = False
        self.nacked = None  # requeue flag

    async def ack(self):
        self.acked = True

    async def nack(self, requeue=True):
        self.nacked = requeue


def _client(channel):
    client = RabbitMQClient(url="amqp://x", queue_name=QUEUE)
    client._connection = FakeConnection(channel)
    return client


def _by_key(channel, key):
    return [m for k, m in channel.default_exchange.published if k == key]


# ----- CC-024: publish / connect / prefetch ---------------------------------


async def test_publish_declares_durable_queue_and_sends_persistent_message():
    ch = FakeChannel()
    await _client(ch).publish({"document_id": "abc"})

    assert ch.declared == [(QUEUE, {"durable": True})]
    (key, msg), = ch.default_exchange.published
    assert key == QUEUE
    assert msg.delivery_mode == aio_pika.DeliveryMode.PERSISTENT
    assert json.loads(msg.body) == {"document_id": "abc"}


async def test_connect_is_idempotent(monkeypatch):
    calls = []
    ch = FakeChannel()

    async def fake_connect_robust(url):
        calls.append(url)
        return FakeConnection(ch)

    monkeypatch.setattr(rmq.aio_pika, "connect_robust", fake_connect_robust)
    client = RabbitMQClient(url="amqp://x", queue_name=QUEUE)
    first = await client.connect()
    second = await client.connect()

    assert first is second
    assert calls == ["amqp://x"]


async def test_consume_sets_prefetch_and_declares_queues():
    ch = FakeChannel()
    stop = asyncio.Event()
    stop.set()
    await _client(ch).consume(_noop, prefetch=7, stop_event=stop)

    assert ch.qos == 7
    names = [n for n, _ in ch.declared]
    assert QUEUE in names and f"{QUEUE}.retry" in names and f"{QUEUE}.dlq" in names
    assert dict(ch.declared)[QUEUE] == {"durable": True}  # unchanged: no argument drift
    retry_args = dict(ch.declared)[f"{QUEUE}.retry"]["arguments"]
    assert retry_args["x-dead-letter-routing-key"] == QUEUE
    assert retry_args["x-dead-letter-exchange"] == ""


async def _noop(_payload):
    return None


# ----- CC-023: failure handling ----------------------------------------------


async def test_success_acks_without_republishing():
    ch = FakeChannel()
    msg = FakeMessage({"document_id": "1"})
    seen = []

    async def handler(payload):
        seen.append(payload)

    await _client(ch)._handle(msg, handler, ch, max_attempts=3)

    assert msg.acked and seen == [{"document_id": "1"}]
    assert ch.default_exchange.published == []


async def test_malformed_json_goes_to_dlq_and_is_acked():
    ch = FakeChannel()
    msg = FakeMessage(b"{not json")

    await _client(ch)._handle(msg, _noop, ch, max_attempts=3)

    assert msg.acked
    (dead,) = _by_key(ch, f"{QUEUE}.dlq")
    assert dead.body == b"{not json"
    assert "malformed" in dead.headers["x-death-reason"]


async def test_non_object_payload_goes_to_dlq():
    ch = FakeChannel()
    msg = FakeMessage([1, 2, 3])
    await _client(ch)._handle(msg, _noop, ch, max_attempts=3)
    assert msg.acked and len(_by_key(ch, f"{QUEUE}.dlq")) == 1


async def test_permanent_error_goes_to_dlq_and_does_not_block():
    ch = FakeChannel()
    msg = FakeMessage({"document_id": "1"})

    async def handler(_payload):
        raise ValueError("bad id")

    await _client(ch)._handle(msg, handler, ch, max_attempts=3)

    assert msg.acked
    (dead,) = _by_key(ch, f"{QUEUE}.dlq")
    assert json.loads(dead.body) == {"document_id": "1"}
    assert "ValueError" in dead.headers["x-death-reason"]
    assert _by_key(ch, f"{QUEUE}.retry") == []


async def test_transient_error_is_retried_with_backoff(monkeypatch):
    monkeypatch.setattr(rmq.settings, "ingest_retry_backoff_seconds", 5.0)
    ch = FakeChannel()
    msg = FakeMessage({"document_id": "1"}, headers={"x-attempt": 2})

    async def handler(_payload):
        raise TransientError("db down")

    await _client(ch)._handle(msg, handler, ch, max_attempts=3)

    assert msg.acked
    (retry,) = _by_key(ch, f"{QUEUE}.retry")
    assert retry.headers["x-attempt"] == 3
    assert retry.expiration == 10  # 5 s * 2 ** (attempt 2 - 1)
    assert retry.delivery_mode == aio_pika.DeliveryMode.PERSISTENT


async def test_transient_error_after_max_attempts_goes_to_dlq():
    ch = FakeChannel()
    msg = FakeMessage({"document_id": "1"}, headers={"x-attempt": 3})

    async def handler(_payload):
        raise TransientError("db down")

    await _client(ch)._handle(msg, handler, ch, max_attempts=3)

    assert msg.acked
    assert _by_key(ch, f"{QUEUE}.retry") == []
    (dead,) = _by_key(ch, f"{QUEUE}.dlq")
    assert "after 3 attempts" in dead.headers["x-death-reason"]


async def test_message_is_requeued_if_dead_lettering_itself_fails():
    class BrokenExchange(FakeExchange):
        async def publish(self, message, routing_key):
            raise ConnectionError("broker gone")

    ch = FakeChannel()
    ch.default_exchange = BrokenExchange()
    msg = FakeMessage(b"garbage")

    await _client(ch)._handle(msg, _noop, ch, max_attempts=3)

    assert not msg.acked
    assert msg.nacked is True  # never lose a message because the DLQ publish failed


async def test_backoff_is_capped():
    assert rmq.retry_delay_seconds(attempt=1, base=5.0) == 5
    assert rmq.retry_delay_seconds(attempt=3, base=5.0) == 20
    assert rmq.retry_delay_seconds(attempt=20, base=5.0) == 300


# ----- CC-023: graceful shutdown ---------------------------------------------


async def test_shutdown_finishes_in_flight_job_then_stops():
    m1, m2 = FakeMessage({"document_id": "1"}), FakeMessage({"document_id": "2"})
    ch = FakeChannel(messages=[m1, m2])
    stop = asyncio.Event()
    started, release, done = asyncio.Event(), asyncio.Event(), []

    async def handler(payload):
        started.set()
        await release.wait()  # job in flight until released
        done.append(payload["document_id"])

    task = asyncio.create_task(_client(ch).consume(handler, stop_event=stop))
    await asyncio.wait_for(started.wait(), 2)
    stop.set()  # SIGTERM arrives mid-job
    await asyncio.sleep(0.05)
    assert not task.done()  # still waiting for the in-flight job
    release.set()
    await asyncio.wait_for(task, 2)

    assert done == ["1"]
    assert m1.acked
    assert not m2.acked and m2.nacked is None  # untouched: broker redelivers it


# --- startup connect retry (broker listener not open yet) -------------------------------


def _flaky_connect(monkeypatch, failures):
    calls = {"n": 0}

    async def fake_connect_robust(url):
        calls["n"] += 1
        if calls["n"] <= failures:
            raise aio_pika.exceptions.AMQPConnectionError("Connect call failed")
        return FakeConnection(FakeChannel())

    monkeypatch.setattr(rmq.aio_pika, "connect_robust", fake_connect_robust)
    return calls


async def test_connect_with_retry_waits_for_the_broker(monkeypatch):
    calls = _flaky_connect(monkeypatch, failures=3)
    client = RabbitMQClient("amqp://x/", QUEUE)
    conn = await client.connect_with_retry(timeout=5, delay=0.01)
    assert conn is client._connection
    assert calls["n"] == 4


async def test_connect_with_retry_gives_up_after_the_timeout(monkeypatch):
    calls = _flaky_connect(monkeypatch, failures=10_000)
    client = RabbitMQClient("amqp://x/", QUEUE)
    with pytest.raises(aio_pika.exceptions.AMQPConnectionError):
        await client.connect_with_retry(timeout=0.05, delay=0.01)
    assert 1 <= calls["n"] < 10_000


async def test_connect_with_retry_timeout_zero_is_a_single_attempt(monkeypatch):
    calls = _flaky_connect(monkeypatch, failures=10_000)
    client = RabbitMQClient("amqp://x/", QUEUE)
    with pytest.raises(aio_pika.exceptions.AMQPConnectionError):
        await client.connect_with_retry(timeout=0, delay=0.01)
    assert calls["n"] == 1


async def test_connect_with_retry_does_not_swallow_other_errors(monkeypatch):
    async def boom(url):
        raise ValueError("bad url")

    monkeypatch.setattr(rmq.aio_pika, "connect_robust", boom)
    with pytest.raises(ValueError):
        await RabbitMQClient("x", QUEUE).connect_with_retry(timeout=5, delay=0.01)
