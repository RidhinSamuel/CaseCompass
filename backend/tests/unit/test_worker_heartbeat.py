"""CC-101 criterion 2: the worker healthcheck reads a heartbeat the event loop writes."""
import asyncio
import os
import time

import pytest

from app.workers import heartbeat

pytestmark = pytest.mark.unit


def test_missing_file_is_unhealthy(tmp_path):
    assert heartbeat.check(tmp_path / "nope", max_age=60) == 1


def test_fresh_heartbeat_is_healthy(tmp_path):
    f = tmp_path / "hb"
    heartbeat.write_heartbeat(f)
    assert heartbeat.check(f, max_age=60) == 0


def test_stale_heartbeat_is_unhealthy(tmp_path):
    f = tmp_path / "hb"
    heartbeat.write_heartbeat(f)
    old = time.time() - 600
    os.utime(f, (old, old))
    assert heartbeat.check(f, max_age=90) == 1


async def test_loop_writes_until_stopped(tmp_path):
    f = tmp_path / "hb"
    stop = asyncio.Event()
    task = asyncio.create_task(heartbeat.heartbeat_forever(stop, f, interval=0.05))
    await asyncio.sleep(0.2)
    first = f.stat().st_mtime
    await asyncio.sleep(0.2)
    assert f.stat().st_mtime > first
    stop.set()
    await asyncio.wait_for(task, 2)


async def test_unwritable_path_does_not_crash_the_worker(tmp_path):
    stop = asyncio.Event()
    task = asyncio.create_task(
        heartbeat.heartbeat_forever(stop, tmp_path / "no-dir" / "hb", interval=0.05)
    )
    await asyncio.sleep(0.15)
    assert not task.done()
    stop.set()
    await asyncio.wait_for(task, 2)


def test_compose_worker_healthcheck_uses_the_heartbeat():
    from pathlib import Path

    text = (Path(__file__).resolve().parents[3] / "docker-compose.yml").read_text()
    assert "app.workers.heartbeat" in text
    assert "ingest_worker'" not in text  # the PID-1 cmdline check is gone


def test_worker_main_uses_the_configured_log_format():
    import inspect

    from app.workers import ingest_worker

    src = inspect.getsource(ingest_worker.main)
    assert "settings.log_format" in src and "heartbeat_forever" in src
