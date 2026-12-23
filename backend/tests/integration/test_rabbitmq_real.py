"""CC-024 criterion 4 and the worker contract: the real client against a real RabbitMQ.

Skipped unless RABBITMQ_TEST_URL is set (the CI job `rabbitmq-integration` sets it to a
RabbitMQ service container). Each test uses its own queue name and deletes the queues after.
"""
import asyncio
import os
import uuid

import pytest

from app.queue.rabbitmq import RabbitMQClient, TransientError

URL = os.environ.get("RABBITMQ_TEST_URL")
pytestmark = [
    pytest.mark.rabbitmq,
    pytest.mark.skipif(not URL, reason="RABBITMQ_TEST_URL not set (needs a real RabbitMQ)"),
]


@pytest.fixture
async def client():
    c = RabbitMQClient(URL, f"cc-test-{uuid.uuid4().hex[:8]}")
    yield c
    conn = await c.connect()
    async with conn.channel() as ch:
        for name in (c.queue_name, c.retry_queue_name, c.dead_letter_queue_name):
            await ch.queue_delete(name)
    await c.close()


async def _consume_until(client, handler, done, **kw):
    stop = asyncio.Event()
    task = asyncio.create_task(client.consume(handler, stop_event=stop, **kw))
    try:
        await asyncio.wait_for(done.wait(), 20)
    finally:
        stop.set()
        await asyncio.wait_for(task, 20)


async def _depth(client, name):
    conn = await client.connect()
    async with conn.channel() as ch:
        q = await ch.declare_queue(name, passive=True)
        return q.declaration_result.message_count


async def test_publish_then_consume_one_message(client):
    seen, done = [], asyncio.Event()

    async def handler(payload):
        seen.append(payload)
        done.set()

    await client.publish({"document_id": "abc"})
    await _consume_until(client, handler, done)
    assert seen == [{"document_id": "abc"}]


async def test_queue_is_durable_and_message_is_persistent(client):
    await client.publish({"document_id": "p1"})
    conn = await client.connect()
    async with conn.channel() as ch:
        q = await ch.declare_queue(client.queue_name, durable=True, passive=False)
        msg = await q.get(no_ack=True)
    assert msg.delivery_mode.value == 2  # PERSISTENT
    # Re-declaring with durable=False must clash with the real broker: it is durable.
    import aio_pika

    async with conn.channel() as ch:
        with pytest.raises(aio_pika.exceptions.ChannelPreconditionFailed):
            await ch.declare_queue(client.queue_name, durable=False)


async def test_connect_reuses_the_connection(client):
    assert await client.connect() is await client.connect()


async def test_poison_message_goes_to_the_dead_letter_queue(client):
    conn = await client.connect()
    async with conn.channel() as ch:
        await ch.declare_queue(client.queue_name, durable=True)
        import aio_pika

        await ch.default_exchange.publish(
            aio_pika.Message(b"not json"), routing_key=client.queue_name
        )
    done = asyncio.Event()

    async def handler(payload):  # never called
        done.set()

    stop = asyncio.Event()
    task = asyncio.create_task(client.consume(handler, stop_event=stop))
    for _ in range(100):
        await asyncio.sleep(0.2)
        if await _depth(client, client.dead_letter_queue_name) == 1:
            break
    stop.set()
    await asyncio.wait_for(task, 20)
    assert await _depth(client, client.dead_letter_queue_name) == 1
    assert not done.is_set()


async def test_transient_error_is_retried_through_the_retry_queue(client, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "ingest_retry_backoff_seconds", 1)
    calls, done = [], asyncio.Event()

    async def handler(payload):
        calls.append(payload)
        if len(calls) == 1:
            raise TransientError("db down")
        done.set()

    await client.publish({"document_id": "retry-me"})
    await _consume_until(client, handler, done, max_attempts=3)
    assert len(calls) == 2


async def test_unacked_messages_are_redelivered_after_shutdown(client):
    for i in range(3):
        await client.publish({"n": i})
    first, done = [], asyncio.Event()
    stop = asyncio.Event()

    async def handler(payload):
        first.append(payload)
        stop.set()  # SIGTERM arrives during job 1
        done.set()

    task = asyncio.create_task(client.consume(handler, prefetch=1, stop_event=stop))
    await asyncio.wait_for(done.wait(), 20)
    await asyncio.wait_for(task, 20)
    assert len(first) == 1
    for _ in range(25):
        if await _depth(client, client.queue_name) == 2:
            break
        await asyncio.sleep(0.2)
    assert await _depth(client, client.queue_name) == 2
