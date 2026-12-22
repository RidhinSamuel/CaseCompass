"""RabbitMQ producer/consumer glue.

We use `aio-pika` because it plays cleanly with FastAPI's async event loop
and handles connection recovery. The producer publishes ingestion jobs;
workers consume them independently so the API stays responsive under load.
"""
import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any

import aio_pika
from aio_pika.abc import AbstractRobustConnection

from app.core.config import settings
from app.core.logging import redact_url
from app.core.observability import metrics

log = logging.getLogger(__name__)

MAX_RETRY_DELAY_SECONDS = 300


class TransientError(Exception):
    """Raised by a handler for a failure worth retrying (DB down, model not ready).

    Anything else a handler raises is treated as permanent and dead-lettered.
    """


class RabbitMQClient:
    """Thin wrapper around aio-pika providing publish + consume helpers.

    A single instance is created at app startup and shared. `connect()`
    is idempotent and safe to call multiple times.
    """

    def __init__(self, url: str, queue_name: str) -> None:
        self.url = url
        self.queue_name = queue_name
        self._connection: AbstractRobustConnection | None = None
        self._lock = asyncio.Lock()
        # Broker state seen by this process. An aio-pika robust connection keeps
        # `is_closed == False` while it reconnects, so the state is tracked with its close and
        # reconnect callbacks and with the outcome of publishes (T-A9-1).
        self._up = False
        self._closing = False

    async def connect(self) -> AbstractRobustConnection:
        """Establish a robust connection with auto-reconnect."""
        async with self._lock:
            if self._connection is None or self._connection.is_closed:
                log.info("Connecting to RabbitMQ at %s", redact_url(self.url))
                self._connection = await aio_pika.connect_robust(self.url)
                self._connection.close_callbacks.add(self._on_connection_lost)
                self._connection.reconnect_callbacks.add(self._on_connection_restored)
                self._up = True
                self._closing = False
        return self._connection

    async def connect_with_retry(
        self, timeout: float | None = None, delay: float | None = None
    ) -> AbstractRobustConnection:
        """Connect, retrying while the broker is not accepting connections yet.

        `aio_pika.connect_robust` only reconnects after a first success; if the first
        attempt is refused it raises. A broker that reports healthy before its AMQP
        listener is up (cold start) would therefore crash the worker. Retries every
        `delay` seconds until `timeout` seconds have passed (defaults: the
        RABBITMQ_CONNECT_* settings), then re-raises the last error.
        """
        timeout = settings.rabbitmq_connect_timeout_seconds if timeout is None else timeout
        delay = settings.rabbitmq_connect_retry_seconds if delay is None else delay
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        attempt = 0
        while True:
            attempt += 1
            try:
                return await self.connect()
            except (OSError, aio_pika.exceptions.AMQPError) as exc:
                if loop.time() + delay > deadline:
                    log.error("RabbitMQ not reachable after %d attempts: %s", attempt, exc)
                    raise
                log.warning(
                    "RabbitMQ not ready (attempt %d), retrying in %.1fs: %s", attempt, delay, exc
                )
                await asyncio.sleep(delay)

    async def _on_connection_lost(self, *_args: Any) -> None:
        self._up = False
        if self._closing:
            log.info("RabbitMQ connection closed")
            return
        log.warning("RabbitMQ connection lost; reconnecting")

    async def _on_connection_restored(self, *_args: Any) -> None:
        self._up = True
        log.info("RabbitMQ connection restored")

    @property
    def is_connected(self) -> bool:
        """True while the broker connection is believed usable. Local state, no network call.

        False before the first connect, after the connection was lost (until aio-pika reports
        it restored), after a failed publish, and after `close()`.
        """
        return self._up and self._connection is not None and not self._connection.is_closed

    async def close(self) -> None:
        self._closing = True  # the close callback then logs INFO, not "connection lost"
        self._up = False
        if self._connection and not self._connection.is_closed:
            await self._connection.close()
            log.info("RabbitMQ connection closed")

    @property
    def retry_queue_name(self) -> str:
        return f"{self.queue_name}.retry"

    @property
    def dead_letter_queue_name(self) -> str:
        return f"{self.queue_name}.dlq"

    async def publish(self, payload: dict[str, Any]) -> None:
        """Publish a durable message to the ingest queue."""
        conn = await self.connect()
        try:
            async with conn.channel() as channel:
                # Declare here to be safe on cold starts. Idempotent.
                queue = await channel.declare_queue(self.queue_name, durable=True)
                await channel.default_exchange.publish(
                    _message(json.dumps(payload).encode("utf-8")),
                    routing_key=queue.name,
                )
        except Exception:
            self._up = False
            raise
        self._up = True
        metrics.queue_published()
        log.debug("Published message to %s: %s", self.queue_name, payload)

    async def _declare_queues(self, channel: Any) -> Any:
        """Declare the work queue, the delayed-retry queue and the dead-letter queue.

        The work queue is declared exactly as before (durable, no arguments) so an
        existing deployment does not hit a queue-argument mismatch. Retries wait in
        `<queue>.retry`, whose messages carry a per-message TTL and are dead-lettered
        back to the work queue (default exchange, routing key = work queue).
        """
        queue = await channel.declare_queue(self.queue_name, durable=True)
        await channel.declare_queue(
            self.retry_queue_name,
            durable=True,
            arguments={
                "x-dead-letter-exchange": "",
                "x-dead-letter-routing-key": self.queue_name,
            },
        )
        await channel.declare_queue(self.dead_letter_queue_name, durable=True)
        return queue

    async def consume(
        self,
        handler: Callable[[dict[str, Any]], Awaitable[None]],
        prefetch: int = 4,
        max_attempts: int | None = None,
        stop_event: asyncio.Event | None = None,
    ) -> None:
        """Consume messages, calling `handler` for each one, until `stop_event` is set.

        Outcomes per message:
        - handler returns: ack.
        - handler raises `TransientError` (DB down, model not ready): re-publish to the
          retry queue with exponential backoff, up to `max_attempts` deliveries, then
          dead-letter it.
        - any other exception, malformed JSON, or a payload that is not a JSON object:
          dead-letter immediately (a poison message never blocks the queue).
        Messages are processed one at a time. On `stop_event` (SIGTERM) the in-flight
        job finishes and is acked; messages not yet started are left unacked, so the
        broker redelivers them to another worker.

        Prefetch is bounded so a single worker doesn't hoard the queue; this lets us
        scale by simply adding more worker containers.
        """
        attempts_cap = max_attempts or settings.max_ingest_attempts
        stop = stop_event or asyncio.Event()
        conn = await self.connect_with_retry()
        channel = await conn.channel()
        await channel.set_qos(prefetch_count=prefetch)
        queue = await self._declare_queues(channel)

        log.info("Worker listening on queue %s (prefetch=%d)", self.queue_name, prefetch)
        stop_wait = asyncio.ensure_future(stop.wait())
        try:
            async with queue.iterator() as it:
                while not stop.is_set():
                    next_msg = asyncio.ensure_future(it.__anext__())
                    await asyncio.wait({next_msg, stop_wait}, return_when=asyncio.FIRST_COMPLETED)
                    if not next_msg.done():
                        next_msg.cancel()
                        break
                    try:
                        message = next_msg.result()
                    except StopAsyncIteration:
                        break
                    await self._handle(message, handler, channel, attempts_cap)
        finally:
            stop_wait.cancel()
            await channel.close()  # unacked (not started) messages go back to the queue
        log.info("Worker stopped consuming from %s", self.queue_name)

    async def _handle(
        self,
        message: Any,
        handler: Callable[[dict[str, Any]], Awaitable[None]],
        channel: Any,
        max_attempts: int,
    ) -> None:
        """Run the handler for one message and ack, retry or dead-letter it."""
        attempt = _attempt_of(message)
        try:
            payload = json.loads(message.body.decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("payload is not a JSON object")
        except (ValueError, UnicodeDecodeError) as exc:
            await self._finish(
                message, channel, self.dead_letter_queue_name, attempt,
                reason=f"malformed message: {exc}",
            )
            return

        try:
            await handler(payload)
        except TransientError as exc:
            if attempt < max_attempts:
                delay = retry_delay_seconds(attempt, settings.ingest_retry_backoff_seconds)
                log.warning(
                    "Transient failure (attempt %d/%d), retrying in %ds: %s",
                    attempt, max_attempts, delay, exc,
                )
                await self._finish(
                    message, channel, self.retry_queue_name, attempt + 1, expiration=delay
                )
            else:
                log.error("Giving up after %d attempts: %s", attempt, exc)
                await self._finish(
                    message, channel, self.dead_letter_queue_name, attempt,
                    reason=f"transient error after {attempt} attempts: {exc}",
                )
        except Exception as exc:  # noqa: BLE001
            log.exception("Handler failed with a permanent error; dead-lettering message")
            await self._finish(
                message, channel, self.dead_letter_queue_name, attempt,
                reason=f"{type(exc).__name__}: {exc}",
            )
        else:
            await message.ack()

    async def _finish(
        self,
        message: Any,
        channel: Any,
        target: str,
        attempt: int,
        *,
        reason: str | None = None,
        expiration: float | None = None,
    ) -> None:
        """Copy the message to `target`, then ack the original.

        If the copy cannot be published the original is nacked with requeue, so a
        broker hiccup never loses a job.
        """
        headers: dict[str, Any] = {"x-attempt": attempt}
        if reason:
            headers["x-death-reason"] = reason[:1000]
        try:
            await channel.default_exchange.publish(
                _message(message.body, headers=headers, expiration=expiration),
                routing_key=target,
            )
        except Exception:  # noqa: BLE001
            log.exception("Could not publish to %s; requeueing the original message", target)
            await message.nack(requeue=True)
            return
        await message.ack()


def _message(
    body: bytes, headers: dict[str, Any] | None = None, expiration: float | None = None
) -> aio_pika.Message:
    return aio_pika.Message(
        body=body,
        delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        content_type="application/json",
        headers=headers,
        expiration=expiration,
    )


def _attempt_of(message: Any) -> int:
    """Delivery attempt of a message (1 for a first delivery)."""
    try:
        return max(1, int((message.headers or {}).get("x-attempt", 1)))
    except (TypeError, ValueError):
        return 1


def retry_delay_seconds(attempt: int, base: float) -> int:
    """Exponential backoff: base * 2**(attempt-1) seconds, capped at 5 minutes."""
    return int(min(base * 2 ** max(attempt - 1, 0), MAX_RETRY_DELAY_SECONDS))


# Module-level singleton used by the FastAPI app + workers.
rabbitmq = RabbitMQClient(
    url=settings.rabbitmq_url,
    queue_name=settings.rabbitmq_ingest_queue,
)
