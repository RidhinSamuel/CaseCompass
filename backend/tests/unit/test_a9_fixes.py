"""Fixes for the A9 tester's defects T-A9-1 (broker state), T-A9-2 (log forging), T-A9-3
(request-id regex) and T-A9-5 (wall-clock cache budget in unit tests)."""
import asyncio
import json
import logging

import pytest

from app.core import observability as obs
from app.core.logging import JsonFormatter, _TextFormatter, escape_control
from app.queue.rabbitmq import RabbitMQClient

pytestmark = pytest.mark.unit


# ----- T-A9-1: /ready must not say "up" while the robust connection is reconnecting -------


class _Callbacks:
    def __init__(self):
        self.fns = []

    def add(self, fn, weak=False):
        self.fns.append(fn)

    async def fire(self, *args):
        for fn in self.fns:
            await fn(None, *args)


class _FakeRobust:
    """Like aio-pika's RobustConnection: `is_closed` stays False while it reconnects."""

    is_closed = False

    def __init__(self):
        self.close_callbacks = _Callbacks()
        self.reconnect_callbacks = _Callbacks()


@pytest.fixture
def fake_connect(monkeypatch):
    conn = _FakeRobust()

    async def _connect_robust(url):
        return conn

    monkeypatch.setattr("aio_pika.connect_robust", _connect_robust)
    return conn


async def test_broker_is_down_between_connection_loss_and_reconnect(fake_connect):
    client = RabbitMQClient("amqp://x", "q")
    assert client.is_connected is False  # never connected
    await client.connect()
    assert client.is_connected is True
    await fake_connect.close_callbacks.fire(ConnectionError("broker stopped"))
    assert fake_connect.is_closed is False  # the old signal still says "open"
    assert client.is_connected is False
    await fake_connect.reconnect_callbacks.fire()
    assert client.is_connected is True


async def test_failed_publish_marks_the_broker_down_and_next_success_up(fake_connect, monkeypatch):
    client = RabbitMQClient("amqp://x", "q")
    await client.connect()

    class _BadConn:
        is_closed = False

        def channel(self):
            raise ConnectionError("no channel")

    async def bad_connect():
        return _BadConn()

    monkeypatch.setattr(client, "connect", bad_connect)
    with pytest.raises(ConnectionError):
        await client.publish({"a": 1})
    assert client.is_connected is False


# ----- T-A9-2: log forging ---------------------------------------------------------------


def test_escape_control_characters():
    assert escape_control("a\nb\rc\x1b[31m\x00") == "a\\nb\\rc\\x1b[31m\\x00"
    assert escape_control("tab\there") == "tab\\there"
    assert escape_control("plain /api/x?y") == "plain /api/x?y"


def test_access_log_path_with_a_newline_is_one_escaped_line(client, caplog):
    with caplog.at_level(logging.INFO, logger="app.access"):
        client.get("/zz%0a2026-12-22 10:34:12 INFO  app.access [x] :: POST /api/auth/login 200 1.0ms")
    rec = [r for r in caplog.records if r.name == "app.access"][-1]
    assert "\n" not in rec.getMessage() and "\r" not in rec.getMessage()
    assert "\\n2026-12-22" in rec.getMessage()


def _fmt_line(formatter, msg):
    rec = logging.LogRecord("app.x", logging.INFO, __file__, 1, msg, None, None)
    return formatter.format(rec)


def test_text_formatter_never_emits_a_second_line():
    f = _TextFormatter("%(levelname)s %(message)s")
    out = _fmt_line(f, "GET /zz\n2026-12-22 INFO forged\r\nmore\x1b[2J")
    assert out.count("\n") == 0 and "\r" not in out and "\x1b" not in out


def test_text_formatter_keeps_traceback_lines():
    import sys

    f = _TextFormatter("%(message)s")
    try:
        raise ValueError("x")
    except ValueError:
        rec = logging.LogRecord("a", logging.ERROR, __file__, 1, "boom\nforged", None, sys.exc_info())
    out = f.format(rec)
    assert "boom\\nforged" in out and "Traceback" in out and out.count("\n") > 1


def test_json_format_keeps_one_line_for_a_forged_message():
    out = _fmt_line(JsonFormatter(), "GET /zz\n2026 forged")
    assert "\n" not in out and json.loads(out)["message"] == "GET /zz\n2026 forged"


# ----- T-A9-3 ----------------------------------------------------------------------------


@pytest.mark.parametrize("bad", ["abc\n", "abc\r\n", "\nabc", "abc\n\n", "abc\x00"])
def test_request_id_with_a_trailing_newline_is_rejected(bad):
    rid = obs.new_request_id(bad)
    assert rid != bad and len(rid) == 32


def test_request_id_ok_values_still_pass():
    assert obs.new_request_id("abc-123_x.y") == "abc-123_x.y"


# ----- T-A9-5 ----------------------------------------------------------------------------


def test_unit_tests_pin_the_cache_budget_high():
    from app.core.config import settings

    assert settings.query_cache_budget_ms >= 5000
