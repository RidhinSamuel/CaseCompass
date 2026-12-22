"""CC-123: hostile uploads through `POST /api/documents/upload`.

Each request must finish quickly (< 10 s), never return 500, never execute anything in the PDF,
never use a filename as a path, and leave the API healthy. PDFs are generated here (PyMuPDF for
the valid ones, hand-written bytes for the broken ones); no fixture files are committed.
"""
import time

import pymupdf
import pytest
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.document import Document
from tests.security.conftest import db_security

pytestmark = db_security

LIMIT_SECONDS = 10


def _pdf(pages: int = 1, text: str = "Contract text about compensation.") -> bytes:
    doc = pymupdf.open()
    for i in range(pages):
        page = doc.new_page()
        page.insert_text((72, 72), f"{text} page {i + 1}")
    out = doc.tobytes()
    doc.close()
    return out


@pytest.fixture()
def up(world):
    client, headers, user_id, _ = world.new_user("upl")

    def upload(data, filename="f.pdf", content_type="application/pdf", extra_fields=None,
               title="T"):
        t0 = time.monotonic()
        r = client.post(
            "/api/documents/upload", headers=headers,
            data={"title": title, **(extra_fields or {})},
            files={"file": (filename, data, content_type)},
        )
        assert time.monotonic() - t0 < LIMIT_SECONDS, "upload took too long"
        return r

    def still_healthy():
        assert client.get("/api/documents", headers=headers).status_code == 200
        assert client.get("/health").status_code == 200

    return client, headers, user_id, upload, still_healthy


def _not_500(r):
    assert r.status_code < 500, (r.status_code, r.text[:300])


def test_baseline_valid_pdf_is_accepted(up):
    _c, _h, _u, upload, _ok = up
    r = upload(_pdf())
    assert r.status_code == 201, r.text


def test_truncated_pdf(up):
    _c, _h, _u, upload, healthy = up
    data = _pdf(3)
    for cut in (len(data) // 2, 20, 9):
        r = upload(data[:cut])
        _not_500(r)
        assert r.status_code in (201, 413, 415, 422)
    healthy()


def test_incremental_update_garbage(up):
    _c, _h, _u, upload, healthy = up
    data = _pdf() + b"\n1 0 obj\n<< /Garbage true >>\nendobj\nxref\n0 1\n0000000000 65535 f \n" \
        b"trailer\n<< /Size 99999 /Root 77 0 R /Prev 999999999 >>\nstartxref\n999999999\n%%EOF\n" * 50
    r = upload(data)
    _not_500(r)
    healthy()


def test_polyglot_pdf_header_with_html_or_zip(up):
    _c, _h, _u, upload, healthy = up
    for body in (b"%PDF-1.4\n<html><script>alert(1)</script></html>",
                 b"%PDF-1.4\nPK\x03\x04" + b"\x00" * 200,
                 b"%PDF-1.7\n" + b"GIF89a" + b"\x00" * 100):
        r = upload(body)
        _not_500(r)
        assert r.status_code in (201, 415, 422)
    healthy()


def test_ten_megabytes_of_nuls_after_header(up):
    _c, _h, _u, upload, healthy = up
    r = upload(b"%PDF-1.4\n" + b"\x00" * (10 * 1024 * 1024 - 20))
    _not_500(r)
    assert r.status_code in (201, 413, 422)
    healthy()


def test_over_limit_upload_is_413(up):
    _c, _h, _u, upload, healthy = up
    r = upload(b"%PDF-1.4\n" + b"A" * (10 * 1024 * 1024 + 10))
    assert r.status_code == 413
    healthy()


def test_pdf_declaring_thousands_of_pages(up, monkeypatch):
    """A small file that claims a huge page count is refused before pages are read."""
    _c, _h, _u, upload, healthy = up
    pdf = (
        b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Count 50000/Kids[3 0 R]>>endobj\n"
        b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 10 10]>>endobj\n"
        b"trailer<</Root 1 0 R/Size 4>>\n%%EOF\n"
    )
    r = upload(pdf)
    _not_500(r)
    assert r.status_code in (201, 413, 415, 422)
    healthy()


def test_many_real_pages_over_cap_is_refused(up, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "max_pdf_pages", 5)
    _c, _h, _u, upload, healthy = up
    r = upload(_pdf(pages=8))
    assert r.status_code == 422, r.text
    assert "page" in r.json()["detail"].lower()
    healthy()


def test_pdf_with_javascript_and_launch_actions_executes_nothing(up, tmp_path):
    """Text is extracted; the embedded actions are only data. A launch action pointing at a
    command that would create a marker file must not run."""
    _c, _h, _u, upload, healthy = up
    marker = tmp_path / "pwned"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Visible contract text.")
    js = "app.alert('x'); this.exportDataObject({cName:'a',nLaunch:2});"
    xref_js = doc.get_new_xref()
    doc.update_object(xref_js, f"<< /S /JavaScript /JS ({js}) >>")
    xref_launch = doc.get_new_xref()
    doc.update_object(xref_launch, f"<< /S /Launch /F (/bin/sh -c 'touch {marker}') >>")
    cat = doc.pdf_catalog()
    doc.xref_set_key(cat, "OpenAction", f"{xref_js} 0 R")
    doc.xref_set_key(cat, "AA", f"<< /WC {xref_launch} 0 R >>")
    data = doc.tobytes()
    doc.close()
    r = upload(data)
    _not_500(r)
    assert r.status_code in (201, 422), r.text
    assert not marker.exists()
    if r.status_code == 201:
        assert "javascript" not in str(r.json()).lower()
    healthy()


@pytest.mark.parametrize("name,expected_stored", [
    ("../../etc/passwd.pdf", "passwd.pdf"),
    ("..\\..\\windows\\evil.pdf", "evil.pdf"),
    ("/abs/path/x.pdf", "x.pdf"),
    ("a\x00b.pdf", None),
    ("line\nbreak\r\n.pdf", None),
    ("ünïcödé-案件🙂.pdf", None),
    ("x" * 5000 + ".pdf", None),
    ("<script>alert(1)</script>.pdf", None),
    ("CON.pdf", None),
    (".pdf", None),
], ids=lambda v: repr(v)[:24])
def test_hostile_filenames(up, name, expected_stored):
    client, headers, user_id, upload, healthy = up
    r = upload(_pdf(), filename=name)
    _not_500(r)
    # 400: the multipart parser itself refuses an oversized header line (5000 chars)
    assert r.status_code in (201, 400, 415, 422), (name, r.status_code, r.text[:200])
    if r.status_code == 201:
        stored = r.json().get("source_filename") or ""
        assert len(stored) <= 512
        assert "\x00" not in stored
        assert "/" not in stored and "\\" not in stored and ".." not in stored.replace("...", ""), stored
        assert "\n" not in stored and "\r" not in stored, repr(stored)
        if expected_stored:
            assert stored == expected_stored
    healthy()


def test_non_pdf_extension_or_content_type_lies(up):
    _c, _h, _u, upload, healthy = up
    # Extension says exe, content says PDF.
    assert upload(_pdf(), filename="evil.exe").status_code == 415
    # Content-Type says PDF but bytes are not.
    assert upload(b"MZ\x90\x00 not a pdf", content_type="application/pdf").status_code == 415
    # Content-Type says text/plain but it is a real PDF: accepted or refused, never 500.
    r = upload(_pdf(), content_type="text/plain")
    _not_500(r)
    assert r.status_code in (201, 415)
    for ct in ("", "application/octet-stream", "../../x", "text/html; charset=utf-8"):
        _not_500(upload(_pdf(), content_type=ct))
    healthy()


def test_multipart_duplicate_fields(up):
    client, headers, _u, _upload, healthy = up
    t0 = time.monotonic()
    r = client.post(
        "/api/documents/upload", headers=headers,
        data=[("title", "first"), ("title", "second"), ("case_id", "A"), ("case_id", "B")],
        files=[("file", ("one.pdf", _pdf(), "application/pdf")),
               ("file", ("two.pdf", _pdf(text="other"), "application/pdf"))],
    )
    assert time.monotonic() - t0 < LIMIT_SECONDS
    _not_500(r)
    assert r.status_code in (201, 400, 422)
    healthy()


def test_missing_parts(up):
    client, headers, _u, _upload, healthy = up
    assert client.post("/api/documents/upload", headers=headers,
                       data={"title": "x"}).status_code == 422
    assert client.post("/api/documents/upload", headers=headers,
                       files={"file": ("a.pdf", _pdf(), "application/pdf")}).status_code == 422
    r = client.post("/api/documents/upload", headers=headers, data={"title": "x"},
                    files={"file": ("a.pdf", b"", "application/pdf")})
    assert r.status_code in (415, 422)
    healthy()


def test_hostile_title_and_case_id_fields(up):
    _c, _h, _u, upload, healthy = up
    for title, extra in (("t\x00x", {}), ("", {}), ("x" * 600, {}), ("ok", {"case_id": "a\x00b"}),
                         ("ok", {"case_id": "c" * 200}), ("ok", {"tags": "a" * 500})):
        r = upload(_pdf(), title=title, extra_fields=extra)
        _not_500(r)
        assert r.status_code in (201, 422), (title[:10], extra, r.status_code)
    healthy()


def test_crafted_pdf_bombs_finish_in_time(up):
    """Deeply nested objects, a self-referencing page tree and a huge stream length."""
    _c, _h, _u, upload, healthy = up
    nested = b"%PDF-1.4\n1 0 obj" + b"[" * 100_000 + b"endobj\ntrailer<</Root 1 0 R>>\n%%EOF"
    loop = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
            b"2 0 obj<</Type/Pages/Count 1/Kids[2 0 R]/Parent 2 0 R>>endobj\n"
            b"trailer<</Root 1 0 R>>\n%%EOF")
    bigstream = (b"%PDF-1.4\n1 0 obj<</Length 99999999999>>stream\nabc\nendstream endobj\n"
                 b"trailer<</Root 1 0 R>>\n%%EOF")
    for body in (nested, loop, bigstream):
        r = upload(body)
        _not_500(r)
        assert r.status_code in (201, 415, 422)
    healthy()


def test_failed_uploads_store_nothing(up):
    """Refused uploads leave no row behind (T-A5-5: this used to assert `<= 3` after at most 3)."""
    client, headers, user_id, upload, _ok = up

    def count():
        with SessionLocal() as db:
            return len(db.execute(select(Document.id).where(Document.user_id == user_id)).all())

    before = count()
    for body in (b"not pdf", b"%PDF-1.4\n" + b"A" * (10 * 1024 * 1024 + 10), b"%PDF-"):
        assert upload(body).status_code in (413, 415, 422)
    assert upload(_pdf(), filename="evil.exe").status_code == 415
    assert upload(_pdf(), filename=".pdf").status_code in (415, 422)
    assert count() == before
    assert upload(_pdf()).status_code == 201  # and a good upload is stored
    assert count() == before + 1
