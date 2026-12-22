"""Extract plain text from PDF bytes using PyMuPDF, with a per-page report.

A PDF can mix digital pages (with a text layer) and scanned pages (images of
paper, no text layer). Without OCR the scanned pages contribute nothing to
search, so instead of dropping them silently we classify every page and
return an ExtractionReport the API stores and shows to the user.
"""
from collections.abc import Callable
from dataclasses import asdict, dataclass, field

import fitz  # PyMuPDF

# Deliberately no `app.core.config` import at module level: the PDF reader child process imports
# this module and must not load the API's settings (and with them `.env`) (T-A3-8). The
# defaults below are read from settings only when a caller does not pass the limits.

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


def extract_pdf_text(
    data: bytes,
    max_pages: int | None = None,
    max_chars: int | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> tuple[str, ExtractionReport]:
    """Return ``(text, report)`` for the given PDF bytes.

    `max_pages` and `max_chars` default to MAX_PDF_PAGES and MAX_RAW_TEXT_CHARS. `progress`, when
    given, is called as `progress(page_number, page_count)` after each page is read (the reader child uses it to tell the API that the
    file is being read page by page and is not stuck inside one page, T-D8-3). The API does
    not call this in its own process: `pdf_isolation` runs it in a child process that can be
    killed, because a hostile file can hold the GIL for seconds (T-A3-1).

    Raises PdfExtractionError if the file is not a readable PDF, is
    encrypted, has too many pages or too much text, or no page has extractable text
    (e.g. a fully scanned PDF).
    """
    if max_pages is None or max_chars is None:
        from app.core.config import settings  # only for in-process callers (tests, tools)

        max_pages = settings.max_pdf_pages if max_pages is None else max_pages
        max_chars = settings.max_raw_text_chars if max_chars is None else max_chars
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        raise PdfExtractionError("File is not a valid or readable PDF") from exc

    try:
        try:
            needs_pass = doc.needs_pass
            # Read before any page is touched: a small file can declare thousands of pages, or a
            # malformed page tree (T-A3-2) makes PyMuPDF raise here.
            page_count = doc.page_count
        except Exception as exc:  # noqa: BLE001
            raise PdfExtractionError("File is not a valid or readable PDF") from exc
        if needs_pass:
            raise PdfExtractionError("Password-protected PDFs are not supported")
        if page_count > max_pages:
            raise PdfExtractionError(
                f"PDF has {page_count} pages; the limit is {max_pages} pages"
            )
        report = ExtractionReport(page_count=page_count)
        total_chars = 0
        texts: list[str] = []
        try:
            for number, page in enumerate(doc, start=1):
                # Postgres TEXT columns reject NUL bytes, which some PDFs contain.
                text = page.get_text("text", sort=True).replace("\x00", "").strip()
                if text:
                    texts.append(text)  # keep even a short header or stamp
                    total_chars += len(text) + 2
                    if total_chars > max_chars:
                        raise PdfExtractionError(
                            f"The PDF text is longer than {max_chars} characters"
                        )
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
                if progress is not None:
                    progress(number, page_count)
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
