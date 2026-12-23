"""Document endpoints: upload (raw text or PDF) and list your own docs."""
import asyncio
import json
import logging
import re
import unicodedata
import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy import Text, case, cast, delete, func, select, update
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.chunk_meta import PERMISSION_PRIVATE, SOURCE_PASTE, SOURCE_UPLOAD
from app.core.config import settings
from app.core.text_safety import clean_tags, has_nul
from app.db.session import get_db
from app.models.document import Document
from app.models.user import User
from app.queue.rabbitmq import rabbitmq
from app.schemas.document import DocumentCreate, DocumentRead, clean_case_id
from app.services.docs_version import bump_docs_version
from app.services.pdf_extract import PdfExtractionError
from app.services.pdf_isolation import (
    PdfClientGoneError,
    PdfReaderBusyError,
    extract_pdf_text_isolated,
)
from app.workers.ingest_meta import public_failure_reason, valid_extraction

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/documents", tags=["documents"])

# Matches `client_max_body_size 10m` in frontend/nginx.conf.
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_FILENAME_CHARS = 512


def _check_quota(db: Session, user: User, new_chars: int) -> None:
    """409 if this document would exceed the per-user document or character cap (0 = off).

    Atomic with the insert that follows (T-A3-4): the user's row is locked (`FOR UPDATE`)
    before the count is read, and the lock is held until the caller commits, so a second
    request of the same user waits here and then sees the first one's document. Other users
    are not blocked.
    """
    max_docs = settings.max_documents_per_user
    max_chars = settings.max_total_chars_per_user
    if not max_docs and not max_chars:
        return
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    count, chars = db.execute(
        select(func.count(Document.id), func.coalesce(func.sum(func.length(Document.raw_text)), 0))
        .where(Document.user_id == user.id)
    ).one()
    if max_docs and count >= max_docs:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Document limit reached ({max_docs} documents). Delete one to add another.",
        )
    if max_chars and chars + new_chars > max_chars:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Storage limit reached ({max_chars} characters in total). Delete a document first.",
        )


def _persist(
    db: Session, user: User, *, title: str, case_id: str | None, raw_text: str,
    metadata: dict, source_filename: str | None, mime_type: str | None,
    tags: list[str], source: str,
) -> Document:
    """Blocking part of a save (quota query, insert, commit); run it in a worker thread."""
    _check_quota(db, user, len(raw_text))
    metadata = {k: v for k, v in metadata.items() if k != "ingest"}
    doc = Document(
        user_id=user.id,
        case_id=case_id,
        title=title,
        source_filename=source_filename,
        mime_type=mime_type,
        raw_text=raw_text,
        status="pending",
        doc_metadata=metadata,
        tags=tags,
        source=source,
        permissions=PERMISSION_PRIVATE,
    )
    db.add(doc)
    bump_docs_version(db, user.id)  # same transaction: cached answers of this user go stale
    db.commit()
    db.refresh(doc)
    return doc


async def _save_and_queue(
    db: Session,
    user: User,
    *,
    title: str,
    case_id: str | None,
    raw_text: str,
    metadata: dict,
    tags: list[str] | None = None,
    source: str = SOURCE_PASTE,
    source_filename: str | None = None,
    mime_type: str | None = None,
) -> Document:
    """Persist a pending document and publish its ingestion job.

    The `ingest` metadata key belongs to the worker (attempt counter, failure reason),
    so a client-supplied one is dropped. All database work runs in a worker thread
    (`asyncio.to_thread`) so a slow query never stalls the event loop (CC-015).
    """
    doc = await asyncio.to_thread(
        _persist, db, user, title=title, case_id=case_id, raw_text=raw_text,
        metadata=metadata, source_filename=source_filename, mime_type=mime_type,
        tags=list(tags or []), source=source,
    )
    await _queue(doc.id)
    return doc


async def _queue(document_id: uuid.UUID) -> None:
    """Publish an ingestion job; a broker outage leaves the document pending."""
    try:
        await rabbitmq.publish({"document_id": str(document_id)})
    except Exception:  # noqa: BLE001
        log.exception(
            "Could not queue ingestion job for document %s; document is saved and remains pending",
            document_id,
        )


def clean_filename(raw: str | None) -> str:
    """The client's file name reduced to a plain, display-safe base name (T-A5-2, T-A5-6).

    Directory parts (`/` or `\\`, so `../../etc/x.pdf` becomes `x.pdf`) and control
    characters (NUL, newlines, tabs, ...) are dropped; Unicode spaces such as the no-break
    space are replaced by a plain space. A name with no stem (`.pdf`, `..pdf`) becomes "" and is
    refused by the caller. A name over 512 characters is cut in the stem so it still ends in
    its extension. The name is only ever stored and shown; the server never opens a path built
    from it.
    """
    name = re.split(r"[\\/]", raw or "")[-1]
    name = "".join(
        " " if unicodedata.category(ch) == "Zs" else ch for ch in name
    )
    name = "".join(ch for ch in name if ch.isprintable()).strip()
    stem, dot, ext = name.rpartition(".")
    if not dot:
        stem, ext = name, ""
    if not stem.strip(" ."):
        return ""
    if len(name) > MAX_FILENAME_CHARS:
        keep = MAX_FILENAME_CHARS - (len(ext) + 1 if dot else 0)
        name = stem[:keep] + (("." + ext) if dot else "")
    return name


def _get_owned(
    db: Session, user: User, document_id: uuid.UUID, *, lock: bool = False
) -> Document:
    """Return the user's document, or 404 (also for other users' documents). `lock` takes a row
    lock (`SELECT ... FOR UPDATE`) held until the transaction ends."""
    doc = db.get(Document, document_id, with_for_update=True) if lock else db.get(Document, document_id)
    if doc is None or doc.user_id != user.id:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@router.post("", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
async def create_document(
    payload: DocumentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Document:
    """Store the raw document and publish an ingestion job.

    The heavy work (chunking + embedding) is done by workers so the API
    returns quickly even under bursty upload traffic.
    """
    return await _save_and_queue(
        db,
        current_user,
        title=payload.title,
        case_id=payload.case_id,
        raw_text=payload.raw_text,
        metadata=payload.metadata,
        tags=payload.tags,
        source=SOURCE_PASTE,
    )


@router.post("/upload", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
async def upload_document(
    request: Request,
    title: str = Form(..., min_length=1, max_length=512),
    case_id: str | None = Form(None, max_length=128),
    tags: list[str] | None = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Document:
    """Accept a PDF, extract its text, then queue ingestion like a text upload.

    The response's `extraction` field reports pages that could not be read
    (scanned or blank), so a partly scanned PDF is not mistaken for complete.
    `tags` may be repeated form fields (`tags=a&tags=b`); they are normalised like the tags of
    a JSON document and the stored `source` is `upload`.
    """
    if title is not None and has_nul(title):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "title must not contain the NUL character (\\u0000)",
        )
    try:
        case_id = clean_case_id(case_id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    try:
        clean = clean_tags(tags, "tags")
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    filename = clean_filename(file.filename)
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only .pdf files are supported"
        )

    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "File too large (max 10 MB)"
        )
    if not data.startswith(b"%PDF-"):
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "File content is not a valid PDF"
        )

    # The user lookup opened a transaction and its pooled connection; the wait for a reader slot
    # (up to PDF_EXTRACT_QUEUE_WAIT_SECONDS) and the parse must not hold it (T-D8-2): ending the
    # transaction returns the connection, and the session takes a new one when it is next used.
    user_id = str(current_user.id)
    db.rollback()
    try:
        # A child process, not a thread: it is killed at the time box and cannot freeze the API.
        text, report = await extract_pdf_text_isolated(
            data,
            user_id=user_id,
            client_ip=request.client.host if request.client else None,
            is_disconnected=request.is_disconnected,
        )
    except PdfExtractionError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    except PdfReaderBusyError as exc:  # no free reader slot (T-A3-7): retry later
        raise HTTPException(
            exc.status_code, exc.message, headers={"Retry-After": str(exc.retry_after)}
        ) from exc
    except PdfClientGoneError:  # nobody is listening any more; stop without storing anything
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Client closed the request") from None
    if report.skipped_pages:
        log.info(
            "PDF %r: text read from %d of %d pages; skipped pages %s (scanned or blank)",
            filename,
            report.text_page_count,
            report.page_count,
            report.skipped_pages,
        )

    return await _save_and_queue(
        db,
        current_user,
        title=title,
        case_id=case_id,
        raw_text=text,
        tags=clean,
        source=SOURCE_UPLOAD,
        # The extraction report is returned to the client so the user can see
        # which pages were not read, instead of assuming the whole file was.
        metadata={"page_count": report.page_count, "extraction": report.to_dict()},
        source_filename=filename,
        mime_type="application/pdf",
    )


def _safe_read_rows(db: Session, *where: Any) -> list[DocumentRead]:
    """Read documents without decoding `doc_metadata` as one value (T-A1b-01/02).

    Used when the ORM load fails because a stored JSONB value cannot be decoded (for
    example a number with thousands of digits). Only the pieces the API shows are taken
    out of the JSON on the server: the failure code as text and the extraction report as
    text. A piece that is missing, of the wrong type or unreadable is dropped, so one
    odd row never fails the list and the user can still see and delete it.
    """
    meta = Document.doc_metadata
    code = case(
        (func.jsonb_typeof(meta["ingest"]["code"]) == "string", meta["ingest"]["code"].astext),
        else_=None,
    )
    extraction = case(
        (func.jsonb_typeof(meta["extraction"]) == "object", cast(meta["extraction"], Text)),
        else_=None,
    )
    stmt = (
        select(
            Document.id, Document.user_id, Document.case_id, Document.title,
            Document.source_filename, Document.status, Document.chunk_count,
            Document.created_at, Document.source, Document.tags,
            code.label("code"), extraction.label("extraction"),
        )
        .where(*where)
        .order_by(Document.created_at.desc())
    )
    out: list[DocumentRead] = []
    for row in db.execute(stmt):
        try:
            report = valid_extraction(json.loads(row.extraction)) if row.extraction else None
        except (ValueError, RecursionError):
            report = None
        reason = public_failure_reason(row.status, {"ingest": {"code": row.code}})
        out.append(
            DocumentRead(
                id=row.id, user_id=row.user_id, case_id=row.case_id, title=row.title,
                source_filename=row.source_filename, status=row.status,
                chunk_count=row.chunk_count, created_at=row.created_at,
                source=row.source, tags=list(row.tags or []),
                extraction=report, failure_reason=reason,
            )
        )
    return out


@router.get("", response_model=list[DocumentRead])
def list_documents(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Any]:
    """List documents owned by the current user."""
    try:
        return list(
            db.execute(
                select(Document)
                .where(Document.user_id == current_user.id)
                .order_by(Document.created_at.desc())
            )
            .scalars()
            .all()
        )
    except (ValueError, TypeError, RecursionError):  # a stored JSONB value the driver cannot decode
        log.exception("Document list: a stored value could not be decoded; using the safe read")
        db.rollback()
        return _safe_read_rows(db, Document.user_id == current_user.id)


@router.get("/{document_id}", response_model=DocumentRead)
def get_document(
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    try:
        return _get_owned(db, current_user, document_id)
    except (ValueError, TypeError, RecursionError):
        log.exception("Document %s: a stored value could not be decoded; using the safe read",
                      document_id)
        db.rollback()
        rows = _safe_read_rows(db, Document.id == document_id, Document.user_id == current_user.id)
        if not rows:
            raise HTTPException(status_code=404, detail="Document not found") from None
        return rows[0]


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Delete a document; its chunks are removed by the ON DELETE CASCADE."""
    try:
        doc = _get_owned(db, current_user, document_id)
        db.delete(doc)
        bump_docs_version(db, current_user.id)  # same transaction: no cached answer may outlive it
        db.commit()
    except (ValueError, TypeError, RecursionError):
        # The row cannot be loaded; delete it by id without decoding it.
        db.rollback()
        result = db.execute(
            delete(Document).where(Document.id == document_id, Document.user_id == current_user.id)
        )
        if result.rowcount == 0:
            db.rollback()
            raise HTTPException(status_code=404, detail="Document not found") from None
        bump_docs_version(db, current_user.id)
        db.commit()


@router.post("/{document_id}/retry", response_model=DocumentRead)
async def retry_document(
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Document:
    """Re-queue a failed document using its stored text (no re-upload needed).

    A row whose stored metadata cannot be decoded (the sweeper/worker mark these
    `corrupt`) is repaired with plain SQL: only that user's own failed row is touched,
    its metadata is reset to `{}` (the raw text and chunks are unaffected) and it is
    queued again (T-A1b-08).
    """
    try:
        doc = await asyncio.to_thread(_requeue_failed, db, current_user, document_id)
    except (ValueError, TypeError, RecursionError):
        await asyncio.to_thread(db.rollback)
        return await _retry_undecodable(db, current_user, document_id)
    await _queue(doc.id)
    return doc


def _requeue_failed(db: Session, user: User, document_id: uuid.UUID) -> Document:
    """Blocking part of a retry: load the owner's failed row and set it back to pending."""
    # Locked, so two concurrent retries of one row cannot both read "failed" (T-A1c-2).
    doc = _get_owned(db, user, document_id, lock=True)
    if doc.status != "failed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only failed documents can be retried (status is '{doc.status}')",
        )
    doc.status = "pending"
    bump_docs_version(db, user.id)
    db.commit()
    db.refresh(doc)
    return doc


def _reset_undecodable(db: Session, user: User, document_id: uuid.UUID) -> None:
    """Set a failed row whose `doc_metadata` cannot be decoded back to `pending`.

    The metadata is replaced by the one part that is still valid and shown to the user: the
    extraction report (and its page count), read through the safe path and re-validated, so a
    partly scanned PDF still says which pages were scanned (T-A1c-1). The UPDATE only matches a
    row that is still `failed`: of two concurrent retries only one changes it, the other gets
    409 and publishes nothing (T-A1c-2).
    """
    rows = _safe_read_rows(db, Document.id == document_id, Document.user_id == user.id)
    if not rows:
        raise HTTPException(status_code=404, detail="Document not found")
    current = rows[0]
    if current.status != "failed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only failed documents can be retried (status is '{current.status}')",
        )
    report = current.extraction
    kept: dict[str, Any] = (
        {"page_count": report.page_count, "extraction": report.model_dump()} if report else {}
    )
    result = db.execute(
        update(Document)
        .where(
            Document.id == document_id,
            Document.user_id == user.id,
            Document.status == "failed",
        )
        .values(status="pending", doc_metadata=kept)
    )
    if result.rowcount == 0:  # another request got there first (or the row was just deleted)
        db.rollback()
        now = db.execute(
            select(Document.status).where(Document.id == document_id, Document.user_id == user.id)
        ).scalar_one_or_none()
        if now is None:
            raise HTTPException(status_code=404, detail="Document not found")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only failed documents can be retried (status is '{now}')",
        )
    bump_docs_version(db, user.id)
    db.commit()


async def _retry_undecodable(db: Session, user: User, document_id: uuid.UUID) -> Any:
    await asyncio.to_thread(_reset_undecodable, db, user, document_id)
    await _queue(document_id)
    rows = await asyncio.to_thread(
        _safe_read_rows, db, Document.id == document_id, Document.user_id == user.id
    )
    return rows[0]
