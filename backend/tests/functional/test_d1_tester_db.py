"""D1 tester probes (strict xfail = confirmed defects, they must flip to pass when fixed).

T-D1-1: the "Relevance %" the UI prints (`hit.score * 100`) is the sigmoid of the raw cross-encoder
logit. For the sample question the HELD paragraph (the one the answer cites) has logit -8.8, so it is
shown as 0.0%, the same as an unrelated header line.
T-D1-2: scripts/e2e.py leaves the API, worker and stub LLM running (ports bound) after Ctrl-C.
"""
import os
import signal
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest
from sqlalchemy import text

needs_db = pytest.mark.skipif(
    os.getenv("RUN_FUNCTIONAL_TESTS") != "1", reason="Set RUN_FUNCTIONAL_TESTS=1 with Postgres."
)
pytestmark = [pytest.mark.functional, needs_db]

ROOT = Path(__file__).resolve().parents[3]
QUESTION = "Did the COVID-19 pandemic excuse the whole delay in handing over possession?"


@pytest.mark.xfail(strict=True, reason="T-D1-1: cited HELD passage is displayed as 0.0% relevance")
def test_cited_held_passage_is_not_shown_as_zero_percent_relevance():
    from app.db.session import SessionLocal
    from app.models.document import Document
    from app.services import hybrid_search as hs
    from app.services.embeddings import embed_query
    from app.services.pdf_extract import extract_pdf_text
    from app.workers.ingest_worker import process_document

    pdf_text, _ = extract_pdf_text(next((ROOT / "samples").glob("*.pdf")).read_bytes())
    with SessionLocal() as db:
        uid = uuid.uuid4()
        db.execute(text("INSERT INTO users (id,email,hashed_password,is_active) "
                        "VALUES (:i,:e,'x',true)"), {"i": uid, "e": f"d1t-{uid}@example.test"})
        db.commit()
        try:
            d = Document(user_id=uid, case_id="D1T", title="t", raw_text=pdf_text,
                         status="pending", doc_metadata={})
            db.add(d)
            db.commit()
            assert process_document(d.id) == "ingested"
            hits = hs.hybrid_search(db, user_id=uid, query_text=QUESTION,
                                    query_embedding=embed_query(QUESTION), top_k=5)
        finally:
            db.execute(text("DELETE FROM users WHERE id=:i"), {"i": uid})
            db.commit()
    held = [h for h in hits if "force majeure clause protects" in " ".join(h.content.split())]
    assert held, "HELD paragraph not retrieved"
    shown = round(held[0].score * 100, 1)  # what frontend/src/pages/Search.tsx prints
    assert shown >= 5.0, f"HELD paragraph shown as {shown}% (rerank logit {held[0].rerank_score:.2f})"


def _port_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


@pytest.mark.xfail(strict=True, reason="T-D1-2: Ctrl-C leaves API/worker/stub LLM running")
def test_e2e_script_stops_its_processes_on_sigint():
    api_port, llm_port = 18700, 18701
    env = {**os.environ, "E2E_API_PORT": str(api_port), "E2E_LLM_PORT": str(llm_port),
           "E2E_DATABASE_URL": os.environ["DATABASE_URL"].rsplit("/", 1)[0] + "/d1t_e2e_int"}
    env.pop("GEMINI_API_KEY", None)
    p = subprocess.Popen([sys.executable, str(ROOT / "scripts" / "e2e.py")],
                         cwd=ROOT / "backend", env=env, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
    try:
        deadline = time.time() + 90
        while time.time() < deadline and not (_port_open(api_port) and _port_open(llm_port)):
            time.sleep(0.5)
        assert _port_open(api_port) and _port_open(llm_port), "test setup: e2e never came up"
        p.send_signal(signal.SIGINT)
        p.wait(timeout=30)
        time.sleep(3)
        still = [n for n, pt in (("api", api_port), ("llm", llm_port)) if _port_open(pt)]
        assert not still, f"after SIGINT these e2e children are still listening: {still}"
    finally:
        if p.poll() is None:
            p.kill()
        for port in (api_port, llm_port):  # clean up what the defect leaks, by port
            subprocess.run(["fuser", "-k", f"{port}/tcp"], check=False, capture_output=True)
        # the worker has no port; it is the only ingest worker this test started
        subprocess.run(["pkill", "-f", "-n", "app.workers.ingest_worker"], check=False)
