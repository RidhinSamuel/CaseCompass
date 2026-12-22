"""D8 tester (independent), real Postgres: a PDF upload that waits for a reader slot must not keep a
pooled database connection (T-D8-2). Strict xfail until the route releases the session before it
waits. Row numbers refer to docs/REQUIREMENTS.md."""
import os

import pytest

from tests.functional import test_a1b_retest_db as a1b

client = a1b.client
users = a1b.users
session_factory = a1b.session_factory
_auth = a1b._auth

pytestmark = [
    pytest.mark.functional,
    pytest.mark.skipif(os.getenv("RUN_FUNCTIONAL_TESTS") != "1",
                       reason="Set RUN_FUNCTIONAL_TESTS=1 with a live Postgres to run."),
]


@pytest.mark.xfail(strict=True, reason="T-D8-2: the upload holds a pooled DB connection while it waits for a reader slot")
def test_upload_waiting_for_the_pdf_reader_holds_no_database_connection(client, users, monkeypatch):
    from app.api.routes import documents as documents_route
    from app.db.session import engine
    from app.services.pdf_extract import ExtractionReport

    seen: dict[str, int] = {}

    async def fake_reader(data, **_kw):
        # Stands in for the up-to-15 s queue wait plus the parse: what is checked out of the pool now?
        seen["checked_out"] = engine.pool.checkedout()
        return "text", ExtractionReport(page_count=1, text_page_count=1)

    monkeypatch.setattr(documents_route, "extract_pdf_text_isolated", fake_reader)
    uid = users()
    r = client.post("/api/documents/upload", headers=_auth(uid), data={"title": "t"},
                    files={"file": ("a.pdf", b"%PDF-1.4 x", "application/pdf")})
    assert r.status_code == 201, r.text
    assert seen["checked_out"] == 0, f"{seen['checked_out']} pooled connection(s) held during the reader wait"
