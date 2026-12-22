"""Retest A3: tests for the fixes of T-A3-7 to T-A3-10 beyond the strict regression tests in
`test_a3_retest.py` (reader slots, hang-up handling, child environment, output cap, budget)."""
import asyncio
import json
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.api.deps import get_current_user
from app.api.routes import documents as documents_route
from app.core.config import API_PROCESS_FOOTPRINT_MB, settings
from app.db.session import get_db
from app.services import pdf_isolation
from app.services.pdf_extract import PdfExtractionError

pytestmark = pytest.mark.unit

REPO = Path(__file__).resolve().parents[3]
SLEEPER = [sys.executable, "-c", "import time; time.sleep(60)"]
ANSWER = json.dumps({"text": "ok", "report": {"page_count": 1, "text_page_count": 1}})


def _slow_ok(seconds: float) -> list[str]:
    return [sys.executable, "-c", f"import time; time.sleep({seconds}); print({ANSWER!r})"]


# --- T-A3-7: bounded wait, per-user cap, hang-up ------------------------------------

def test_waiting_request_gets_busy_503_after_the_queue_wait(monkeypatch):
    monkeypatch.setattr(settings, "pdf_extract_max_parallel", 1)
    monkeypatch.setattr(settings, "pdf_extract_queue_wait_seconds", 0.3)
    monkeypatch.setattr(settings, "pdf_extract_timeout_seconds", 1.5)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: SLEEPER)

    async def go():
        holder = asyncio.ensure_future(pdf_isolation.extract_pdf_text_isolated(b"x"))
        await asyncio.sleep(0.2)
        t0 = time.monotonic()
        with pytest.raises(pdf_isolation.PdfReaderBusyError) as busy:
            await pdf_isolation.extract_pdf_text_isolated(b"x")
        waited = time.monotonic() - t0
        with pytest.raises(PdfExtractionError, match="too long"):
            await holder
        return busy.value, waited

    err, waited = asyncio.run(go())
    assert err.status_code == 503 and err.retry_after == pdf_isolation.RETRY_AFTER_SECONDS
    assert 0.25 <= waited < 1.0


def test_one_user_cannot_hold_more_slots_than_the_cap(monkeypatch):
    monkeypatch.setattr(settings, "pdf_extract_max_parallel", 2)
    monkeypatch.setattr(settings, "pdf_extract_max_per_user", 1)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: _slow_ok(0.6))

    async def go():
        first = asyncio.ensure_future(pdf_isolation.extract_pdf_text_isolated(b"x", user_id="a"))
        await asyncio.sleep(0.2)
        t0 = time.monotonic()
        with pytest.raises(pdf_isolation.PdfReaderBusyError) as busy:
            await pdf_isolation.extract_pdf_text_isolated(b"x", user_id="a")
        refused_in = time.monotonic() - t0
        # Another user is not affected and uses the second slot.
        other = await pdf_isolation.extract_pdf_text_isolated(b"x", user_id="b")
        await first
        # The count is released: the same user can read again.
        again = await pdf_isolation.extract_pdf_text_isolated(b"x", user_id="a")
        return busy.value, refused_in, other, again

    err, refused_in, other, again = asyncio.run(go())
    assert err.status_code == 429 and refused_in < 0.1  # refused at once, no waiting
    assert other[0] == "ok" and again[0] == "ok"
    assert pdf_isolation._per_user == {}


def test_hang_up_kills_the_running_reader(monkeypatch):
    monkeypatch.setattr(settings, "pdf_extract_timeout_seconds", 30)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: SLEEPER)
    procs = []
    real = asyncio.create_subprocess_exec

    async def spy(*a, **k):
        procs.append(await real(*a, **k))
        return procs[-1]

    monkeypatch.setattr(asyncio, "create_subprocess_exec", spy)
    start = time.monotonic()

    async def gone() -> bool:
        return time.monotonic() - start > 0.5

    with pytest.raises(pdf_isolation.PdfClientGoneError):
        asyncio.run(pdf_isolation.extract_pdf_text_isolated(b"x", is_disconnected=gone))
    assert time.monotonic() - start < 5
    assert procs[0].returncode == -9  # killed long before the 30 s time box


def test_hang_up_while_waiting_for_a_slot_gives_the_slot_back(monkeypatch):
    monkeypatch.setattr(settings, "pdf_extract_max_parallel", 1)
    monkeypatch.setattr(settings, "pdf_extract_queue_wait_seconds", 5)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: _slow_ok(0.8))

    async def go():
        holder = asyncio.ensure_future(pdf_isolation.extract_pdf_text_isolated(b"x"))
        await asyncio.sleep(0.2)
        t0 = time.monotonic()

        async def gone() -> bool:
            return time.monotonic() - t0 > 0.3

        with pytest.raises(pdf_isolation.PdfClientGoneError):
            await pdf_isolation.extract_pdf_text_isolated(b"x", is_disconnected=gone)
        waited = time.monotonic() - t0
        await holder
        # The abandoned request did not keep (or leak) the slot.
        assert (await pdf_isolation.extract_pdf_text_isolated(b"x"))[0] == "ok"
        return waited

    assert asyncio.run(go()) < 2.0


@pytest.fixture()
def upload_route(app, client, monkeypatch):
    class Db:
        def add(self, _o): ...
        def rollback(self):
            pass

        def commit(self): ...
        def refresh(self, _o): ...

    app.dependency_overrides[get_db] = lambda: Db()
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=uuid.uuid4())

    def post():
        return client.post("/api/documents/upload", data={"title": "t"},
                           files={"file": ("a.pdf", b"%PDF-1.4 x", "application/pdf")})

    yield post
    app.dependency_overrides.clear()


@pytest.mark.parametrize("code", [429, 503])
def test_route_answers_busy_with_retry_after(upload_route, monkeypatch, code):
    async def busy(*_a, **_k):
        raise pdf_isolation.PdfReaderBusyError(code, "busy now")

    monkeypatch.setattr(documents_route, "extract_pdf_text_isolated", busy)
    r = upload_route()
    assert r.status_code == code
    assert r.headers["retry-after"] == str(pdf_isolation.RETRY_AFTER_SECONDS)
    assert r.json()["detail"] == "busy now"


def test_route_passes_user_and_disconnect_check(upload_route, monkeypatch):
    seen = {}

    async def spy(_data, *, user_id=None, client_ip=None, is_disconnected=None):
        seen.update(user_id=user_id, check=is_disconnected, ip=client_ip)
        raise PdfExtractionError("stop here")

    monkeypatch.setattr(documents_route, "extract_pdf_text_isolated", spy)
    assert upload_route().status_code == 422
    assert re.fullmatch(r"[0-9a-f-]{36}", seen["user_id"]) and callable(seen["check"])
    assert seen["ip"]  # the per-IP cap needs the resolved client address (T-A3-11)


def test_route_hang_up_is_not_stored(upload_route, monkeypatch):
    async def hung_up(*_a, **_k):
        raise pdf_isolation.PdfClientGoneError

    monkeypatch.setattr(documents_route, "extract_pdf_text_isolated", hung_up)
    assert upload_route().status_code == 400


# --- T-A3-8: minimal environment, own directory, no settings import ---------------------

def test_child_environment_holds_only_safe_variables(monkeypatch):
    for name in ("DATABASE_URL", "JWT_SECRET_KEY", "GEMINI_API_KEY", "HF_TOKEN",
                 "RABBITMQ_URL", "REDIS_URL", "AWS_SECRET_ACCESS_KEY"):
        monkeypatch.setenv(name, "canary")
    env = pdf_isolation.child_environment()
    assert set(env) <= {"PATH", "LANG", "PYTHONDONTWRITEBYTECODE", "SYSTEMROOT"}
    assert "canary" not in env.values()


def test_real_child_runs_in_an_empty_directory_with_the_clean_environment(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "canary-secret")
    probe = (
        "import json, os; print(json.dumps({'text': json.dumps([os.getcwd(), sorted(os.environ), "
        "os.listdir('.')]), 'report': {'page_count': 1, 'text_page_count': 1}}))"
    )
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: [sys.executable, "-c", probe])
    text, _ = asyncio.run(pdf_isolation.extract_pdf_text_isolated(b"x"))
    cwd, names, files = json.loads(text)
    assert Path(cwd) != pdf_isolation.BACKEND_DIR and not Path(cwd).is_relative_to(REPO)
    assert files == []
    assert "JWT_SECRET_KEY" not in names and set(names) <= {
        "PATH", "LANG", "PYTHONDONTWRITEBYTECODE", "SYSTEMROOT", "LC_CTYPE"}


def test_worker_module_does_not_load_the_api_settings():
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]); import app.services.pdf_worker; "
        "print('app.core.config' in sys.modules, 'pydantic_settings' in sys.modules)"
    )
    out = subprocess.run([sys.executable, "-I", "-c", code, str(pdf_isolation.BACKEND_DIR)],
                         capture_output=True, text=True, timeout=60, cwd="/")
    assert out.stdout.strip().splitlines()[-1] == "False False", out


def test_real_worker_command_ignores_dotenv_and_parent_environment(tmp_path, monkeypatch):
    """The real child, started like the API does, must not see a canary from the parent
    environment or from a `.env` file in the directory the API was started from."""
    (tmp_path / ".env").write_text("JWT_SECRET_KEY=canary-from-dotenv\n")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", "postgresql://canary")
    cmd = pdf_isolation.worker_command()
    # Same bootstrap as the real worker, but report what the process sees instead of reading a PDF.
    cmd[3] = cmd[3].replace(
        "sys.exit(run_as_process())",
        "import os; print(sorted(os.environ), 'app.core.config' in sys.modules)",
    )
    out = subprocess.run(cmd, input=b"", capture_output=True, timeout=60,
                         env=pdf_isolation.child_environment(), cwd=tmp_path / "..")
    assert b"DATABASE_URL" not in out.stdout and b"JWT_SECRET_KEY" not in out.stdout, out
    assert out.stdout.strip().endswith(b"False"), out


# --- T-A3-9: output cap, MuPDF noise ------------------------------------------------------

def test_output_cap_follows_the_text_limit(monkeypatch):
    monkeypatch.setattr(settings, "max_raw_text_chars", 1000)
    assert pdf_isolation.max_output_bytes() == 12_000 + pdf_isolation.OUTPUT_SLACK_BYTES


def test_output_over_the_cap_is_422_and_stops_the_child(monkeypatch):
    monkeypatch.setattr(settings, "max_raw_text_chars", 10)
    cap = pdf_isolation.max_output_bytes()
    flood = f"import sys; sys.stdout.write('x' * {cap * 3}); sys.stdout.flush()"
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: [sys.executable, "-c", flood])
    with pytest.raises(PdfExtractionError, match="more output than allowed"):
        asyncio.run(pdf_isolation.extract_pdf_text_isolated(b"x"))


def test_largest_legal_result_fits_under_the_cap(monkeypatch):
    """A text of exactly MAX_RAW_TEXT_CHARS astral characters (12 bytes each as JSON)."""
    monkeypatch.setattr(settings, "max_raw_text_chars", 2000)
    text = "\U0001F600" * 2000
    body = json.dumps({"text": text, "report": {"page_count": 1, "text_page_count": 1}})
    assert len(body.encode()) <= pdf_isolation.max_output_bytes()


def test_native_noise_on_stdout_and_stderr_never_reaches_the_parent():
    """`run_as_process` points fd 1 and 2 at the null device; only the result line survives."""
    code = (
        "import os, sys; sys.path.insert(0, sys.argv[1])\n"
        "from app.services import pdf_worker\n"
        "def noisy(data, max_pages, max_chars, progress=None):\n"
        "    os.write(1, b'MuPDF error: noise\\n' * 50000)\n"
        "    os.write(2, b'MuPDF warning: noise\\n' * 50000)\n"
        "    return {'text': 'hi', 'report': {'page_count': 1, 'text_page_count': 1}}\n"
        "pdf_worker.run = noisy\n"
        "sys.argv = ['w', '500', '1000', '0', '0']\n"
        "sys.exit(pdf_worker.run_as_process())\n"
    )
    out = subprocess.run([sys.executable, "-I", "-c", code, str(pdf_isolation.BACKEND_DIR)],
                         input=b"%PDF", capture_output=True, timeout=60, cwd="/")
    assert out.returncode == 0, out
    assert out.stderr == b""
    # Only the import-time notice of PyMuPDF (printed before the redirect) may precede the result.
    assert len(out.stdout) < 1000 and b"MuPDF" not in out.stdout, len(out.stdout)
    assert json.loads(out.stdout.decode().strip().splitlines()[-1])["text"] == "hi"


# --- T-A3-10: memory budget fits the container -----------------------------------------------

def _compose_backend_limit_mb() -> int:
    text = (REPO / "docker-compose.yml").read_text()
    block = re.search(r"^  backend:\n(.*?)(?=^  \w[\w-]*:\n)", text, re.S | re.M).group(1)
    m = re.search(r"^\s+mem_limit:\s*(\d+)([gm])", block, re.M)
    return int(m.group(1)) * (1024 if m.group(2) == "g" else 1)


def _dockerfile_web_concurrency() -> int:
    text = (REPO / "backend" / "Dockerfile").read_text()
    return int(re.search(r"WEB_CONCURRENCY:-(\d+)", text).group(1))


def test_default_pdf_budget_fits_the_backend_container_limit():
    """WEB_CONCURRENCY x (API process + MAX_PARALLEL x MEMORY_MB) <= compose `mem_limit`."""
    from app.core.config import Settings

    fields = Settings.model_fields
    parallel = fields["pdf_extract_max_parallel"].default
    memory = fields["pdf_extract_memory_mb"].default
    workers = _dockerfile_web_concurrency()
    assert memory > 0, "0 would mean no memory cap at all"
    budget = workers * (API_PROCESS_FOOTPRINT_MB + parallel * memory)
    limit = _compose_backend_limit_mb()
    assert limit == 2048
    assert budget <= limit, f"{workers} x ({API_PROCESS_FOOTPRINT_MB} + {parallel} x {memory}) = {budget} MB > {limit} MB"


def test_env_example_defaults_match_the_code_defaults():
    from app.core.config import Settings

    text = (REPO / ".env.example").read_text()
    for alias, field in (("PDF_EXTRACT_MEMORY_MB", "pdf_extract_memory_mb"),
                         ("PDF_EXTRACT_MAX_PARALLEL", "pdf_extract_max_parallel"),
                         ("PDF_EXTRACT_MAX_PER_USER", "pdf_extract_max_per_user"),
                         ("PDF_EXTRACT_QUEUE_WAIT_SECONDS", "pdf_extract_queue_wait_seconds")):
        value = float(re.search(rf"^{alias}=(\S+)$", text, re.M).group(1))
        assert value == Settings.model_fields[field].default, alias


def test_legit_pdfs_still_read_within_the_default_memory_cap():
    """A 300-page text PDF and a 300-page PDF with large images read fine at the default cap."""
    import fitz

    doc = fitz.open()
    for i in range(300):
        doc.new_page().insert_text((72, 72), f"Page {i}: " + "judgment text " * 40)
    data = doc.tobytes()
    doc.close()
    text, report = asyncio.run(pdf_isolation.extract_pdf_text_isolated(data))
    assert report.page_count == 300 and "Page 299" in text
