"""Extract plain text from PDF bytes using PyMuPDF, with a per-page report.

A PDF can mix digital pages (with a text layer) and scanned pages (images of
paper, no text layer). Without OCR the scanned pages contribute nothing to
search, so instead of dropping them silently we classify every page and
return an ExtractionReport the API stores and shows to the user.
"""
from dataclasses import asdict, dataclass, field

import fitz  # PyMuPDF

from app.core.config import settings

# A page mostly covered by an image with only this little text (a header,
# footer, page number or stamp) is a scanned page.
SCANNED_IMAGE_COVERAGE = 0.5
SCANNED_MAX_TEXT_CHARS = 200
# A text page whose images cover at least this share of its area also has
# visual content (photos, scanned inserts, charts) whose text was not read.
LARGE_IMAGE_COVERAGE = 0.25


class PdfExtractionError(Exception):
    """Raised when a PDF cannot be turned into usable text."""


@dataclass
class ExtractionReport:
    """What was and wasn't read from a PDF. Page numbers are 1-based."""

    page_count: int
    text_page_count: int = 0
    # No usable text but images present: almost always scanned pages (needs OCR).
    scanned_pages: list[int] = field(default_factory=list)
    # No text and no images.
    blank_pages: list[int] = field(default_factory=list)
    # Text was read, but large images on the page were not.
    pages_with_unread_images: list[int] = field(default_factory=list)

    @property
    def skipped_pages(self) -> list[int]:
        return sorted(self.scanned_pages + self.blank_pages)

    def to_dict(self) -> dict:
        return asdict(self)


def _image_coverage(page: "fitz.Page") -> float:
    page_area = abs(page.rect)
    if not page_area:
        return 0.0
    covered = 0.0
    for info in page.get_image_info():
        covered += abs(fitz.Rect(info["bbox"]) & page.rect)
    return min(covered / page_area, 1.0)


def extract_pdf_text(data: bytes) -> tuple[str, ExtractionReport]:
    """Return ``(text, report)`` for the given PDF bytes.

    Raises PdfExtractionError if the file is not a readable PDF, is
    encrypted, or no page has extractable text (e.g. a fully scanned PDF).
    """
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        raise PdfExtractionError("File is not a valid or readable PDF") from exc

    try:
        if doc.needs_pass:
            raise PdfExtractionError("Password-protected PDFs are not supported")
        # Checked before any page is read: a small file can declare thousands of pages.
        if doc.page_count > settings.max_pdf_pages:
            raise PdfExtractionError(
                f"PDF has {doc.page_count} pages; the limit is {settings.max_pdf_pages} pages"
            )
        report = ExtractionReport(page_count=doc.page_count)
        texts: list[str] = []
        try:
            for number, page in enumerate(doc, start=1):
                # Postgres TEXT columns reject NUL bytes, which some PDFs contain.
                text = page.get_text("text", sort=True).replace("\x00", "").strip()
                if text:
                    texts.append(text)  # keep even a short header or stamp
                chars = len("".join(text.split()))
                coverage = _image_coverage(page)
                if chars == 0:
                    if coverage > 0:
                        report.scanned_pages.append(number)
                    else:
                        report.blank_pages.append(number)
                elif coverage >= SCANNED_IMAGE_COVERAGE and chars < SCANNED_MAX_TEXT_CHARS:
                    report.scanned_pages.append(number)
                else:
                    report.text_page_count += 1
                    if coverage >= LARGE_IMAGE_COVERAGE:
                        report.pages_with_unread_images.append(number)
        except PdfExtractionError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise PdfExtractionError("Could not read text from PDF") from exc
    finally:
        doc.close()

    if report.text_page_count == 0:
        reason = (
            "it looks scanned (pages are images)"
            if report.scanned_pages
            else "its pages are blank"
        )
        raise PdfExtractionError(
            f"No extractable text found in this PDF: {reason}. "
            "Scanned PDFs aren't supported yet; run OCR on it first."
        )
    return "\n\n".join(texts), report
