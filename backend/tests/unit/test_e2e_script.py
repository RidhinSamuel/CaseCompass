"""Process handling of scripts/e2e.py (T-D1-2, T-D1-3), without starting the stack."""
import importlib.util
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "e2e.py"


@pytest.fixture()
def e2e():
    spec = importlib.util.spec_from_file_location("e2e_script", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    yield mod
    mod.procs.clear()


def test_port_in_use_detects_a_listener(e2e):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        port = s.getsockname()[1]
        assert e2e.port_in_use(port)
    assert not e2e.port_in_use(port)


def test_stop_all_terminates_every_child(e2e):
    kids = [subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"]) for _ in range(2)]
    e2e.procs.update({"a": kids[0], "b": kids[1]})
    e2e.stop_all()
    assert all(k.poll() is not None for k in kids)


def test_stop_all_kills_a_child_that_ignores_sigterm(e2e, monkeypatch):
    code = "import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print('up', flush=True); time.sleep(60)"
    kid = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE)
    kid.stdout.readline()  # handler installed
    e2e.procs["x"] = kid
    monkeypatch.setattr(e2e, "STOP_TIMEOUT", 0.5)
    e2e.stop_all()
    assert kid.poll() is not None


def test_signal_handler_raises_so_the_finally_block_runs(e2e):
    with pytest.raises(KeyboardInterrupt):
        e2e._raise_on_signal(signal.SIGTERM, None)


def test_main_refuses_to_start_when_ports_are_taken(tmp_path):
    """Run the real __main__ block with both ports pre-bound: it must refuse to start (exit 1)."""
    with socket.socket() as a, socket.socket() as b:
        for s in (a, b):
            s.bind(("127.0.0.1", 0))
            s.listen()
        env = {"E2E_API_PORT": str(a.getsockname()[1]), "E2E_LLM_PORT": str(b.getsockname()[1]),
               "PATH": "/usr/bin:/bin"}
        t0 = time.time()
        r = subprocess.run([sys.executable, str(SCRIPT)], env=env, capture_output=True, text=True,
                           timeout=60)
    assert r.returncode == 1
    assert "already listening" in r.stderr
    assert time.time() - t0 < 30
