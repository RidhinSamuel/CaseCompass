"""Unit tests for PDF text extraction and the per-page extraction report."""
import fitz
import pytest

from app.services.pdf_extract import PdfExtractionError, extract_pdf_text

pytestmark = pytest.mark.unit

TEXT = "The appellant booked Flat B-704; possession was promised by 30 June 2020."


def _scan_pixmap() -> fitz.Pixmap:
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 60, 80), False)
    pix.clear_with(230)
    return pix


def _make_pdf(pages: list[str]) -> bytes:
    """Build a PDF from page specs.

    "text:<s>"   a digital page with text s
    "scan"       a scanned page: a full-page image and no text layer
    "scan+footer" a scanned page with a small text footer (page number)
    "text+photo" a digital page that also has a large photo
    "blank"      an empty page
    """
    doc = fitz.open()
    for spec in pages:
        page = doc.new_page()
        if spec.startswith("text"):
            page.insert_text((72, 72), spec.split(":", 1)[1] if ":" in spec else TEXT)
        if spec in ("scan", "scan+footer"):
            page.insert_image(page.rect, pixmap=_scan_pixmap())
        if spec == "scan+footer":
            page.insert_text((280, 820), "Page 31")
        if spec == "text+photo":
            page.insert_text((72, 72), TEXT)
            page.insert_image(fitz.Rect(72, 150, 520, 600), pixmap=_scan_pixmap())
    data = doc.tobytes()
    doc.close()
    return data


def test_extracts_text_and_page_count():
    text, report = extract_pdf_text(_make_pdf(["text:Hello judgment", "text:Second page"]))
    assert report.page_count == 2
    assert report.text_page_count == 2
    assert report.skipped_pages == []
    assert "Hello judgment" in text
    assert "Second page" in text


def test_partly_scanned_pdf_reports_skipped_pages():
    """30 digital pages followed by 30 scanned annexes: accepted, but the
    report must say pages 31-60 were not read."""
    text, report = extract_pdf_text(_make_pdf(["text"] * 30 + ["scan"] * 30))
    assert report.page_count == 60
    assert report.text_page_count == 30
    assert report.scanned_pages == list(range(31, 61))
    assert report.skipped_pages == list(range(31, 61))
    assert TEXT in text


def test_scanned_page_with_footer_text_still_counts_as_scanned():
    _, report = extract_pdf_text(_make_pdf(["text", "scan+footer"]))
    assert report.scanned_pages == [2]
    assert report.text_page_count == 1


def test_blank_and_photo_pages_are_reported():
    _, report = extract_pdf_text(_make_pdf(["text", "blank", "text+photo"]))
    assert report.blank_pages == [2]
    assert report.pages_with_unread_images == [3]
    assert report.text_page_count == 2


def test_short_text_page_is_kept():
    text, report = extract_pdf_text(_make_pdf(["text", "text:ANNEXURE B"]))
    assert report.text_page_count == 2
    assert "ANNEXURE B" in text


def test_blank_pdf_raises():
    with pytest.raises(PdfExtractionError, match="pages are blank"):
        extract_pdf_text(_make_pdf(["blank"]))


def test_fully_scanned_pdf_raises_with_reason():
    with pytest.raises(PdfExtractionError, match="looks scanned"):
        extract_pdf_text(_make_pdf(["scan", "scan"]))


def test_random_bytes_raise():
    with pytest.raises(PdfExtractionError):
        extract_pdf_text(b"not a pdf at all \x00\x01\x02")
