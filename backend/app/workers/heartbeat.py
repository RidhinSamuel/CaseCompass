"""Worker liveness heartbeat (CC-101 criterion 2).

The ingest worker's event loop calls `heartbeat_forever`, which touches a file every few
seconds. The container healthcheck runs `python -m app.workers.heartbeat` and fails when the file
is missing or older than `--max-age` seconds, so a worker whose loop is stuck (consumer hung,
loop blocked) turns unhealthy. Long jobs run in a thread (`asyncio.to_thread`), so a slow
embedding does not stop the heartbeat. It does not prove the broker connection is good: the
robust connection reconnects by itself, and a broker outage is logged by the worker.
"""
import argparse
import asyncio
import logging
import os
import sys
import time
from contextlib import suppress
from pathlib import Path

from app.core.config import settings

log = logging.getLogger(__name__)


def write_heartbeat(path: str | os.PathLike) -> None:
    p = Path(path)
    p.touch()
    now = time.time()
    os.utime(p, (now, now))


async def heartbeat_forever(
    stop: asyncio.Event, path: str | os.PathLike | None = None, interval: float = 15.0
) -> None:
    """Touch `path` every `interval` seconds until `stop` is set. Never raises."""
    target = path or settings.worker_heartbeat_file
    warned = False
    while not stop.is_set():
        try:
            write_heartbeat(target)
        except OSError as exc:
            if not warned:  # once, not every 15 s
                log.warning("Cannot write the worker heartbeat file %s: %s", target, exc)
                warned = True
        with suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=interval)


def check(path: str | os.PathLike, max_age: float) -> int:
    """Exit code for the healthcheck: 0 if the heartbeat is at most `max_age` seconds old."""
    try:
        age = time.time() - Path(path).stat().st_mtime
    except OSError:
        return 1
    return 0 if age <= max_age else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Worker heartbeat healthcheck")
    parser.add_argument("--max-age", type=float, default=90.0)
    parser.add_argument("--path", default=None)
    args = parser.parse_args(argv)
    return check(args.path or settings.worker_heartbeat_file, args.max_age)


if __name__ == "__main__":
    sys.exit(main())
