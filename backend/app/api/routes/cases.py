"""Case endpoints. A case is derived: the caller's documents grouped by `case_id`.

Every query is filtered by the caller's `user_id`, so another user's case never appears
in the list and its detail answers `404` (never `403`, so its existence is not revealed).
"""
import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routes.documents import _safe_read_rows
from app.db.session import get_db
from app.models.document import Document
from app.models.user import User
from app.schemas.case import CaseDetail, CaseSummary
from app.schemas.document import blank_case_id_pattern

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/cases", tags=["cases"])


def summarize(rows: list[Any]) -> list[CaseSummary]:
    """Fold (case_id, status, documents, chunks, newest) group rows into one summary per
    case, newest activity first."""
    cases: dict[str, dict] = {}
    for case_id, doc_status, docs, chunks, newest in rows:
        c = cases.setdefault(
            case_id,
            {"document_count": 0, "chunk_count": 0, "status_counts": {}, "last_activity": newest},
        )
        c["document_count"] += docs
        c["chunk_count"] += chunks or 0
        c["status_counts"][doc_status] = c["status_counts"].get(doc_status, 0) + docs
        if newest > c["last_activity"]:
            c["last_activity"] = newest
    out = [CaseSummary(case_id=k, **v) for k, v in cases.items()]
    out.sort(key=lambda s: (s.last_activity, s.case_id), reverse=True)
    return out


def _summary_rows(db: Session, user: User, case_id: str | None = None) -> list[Any]:
    stmt = (
        select(
            Document.case_id,
            Document.status,
            func.count(Document.id),
            func.coalesce(func.sum(Document.chunk_count), 0),
            func.max(Document.created_at),
        )
        .where(
            Document.user_id == user.id,
            Document.case_id.is_not(None),
            # Rows stored before blank ids were normalised to NULL are not cases. "Blank" is the
            # same rule as `clean_case_id` (whitespace of any kind and invisible format
            # characters), not just spaces (T-B2-7).
            Document.case_id.op("!~")(blank_case_id_pattern()),
        )
        .group_by(Document.case_id, Document.status)
    )
    if case_id is not None:
        stmt = stmt.where(Document.case_id == case_id)
    return list(db.execute(stmt).all())


@router.get("", response_model=list[CaseSummary])
def list_cases(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[CaseSummary]:
    """The caller's cases with document counts, chunk counts and counts per status.

    Documents without a `case_id` are not part of any case. Only counts are read, so a
    document whose stored metadata cannot be decoded still counts.
    """
    return summarize(_summary_rows(db, current_user))


@router.get("/{case_id:path}", response_model=CaseDetail)
def get_case(
    case_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """One case with its documents (newest first). `404` if it is not the caller's."""
    if "\x00" in case_id:  # Postgres cannot store NUL, so no such case exists (T-B2-1)
        raise HTTPException(status_code=404, detail="Case not found")
    summaries = summarize(_summary_rows(db, current_user, case_id))
    if not summaries:
        raise HTTPException(status_code=404, detail="Case not found")
    where = (Document.user_id == current_user.id, Document.case_id == case_id)
    try:
        docs: list[Any] = list(
            db.execute(select(Document).where(*where).order_by(Document.created_at.desc()))
            .scalars()
            .all()
        )
    except (ValueError, TypeError, RecursionError):
        log.exception("Case documents: a stored value could not be decoded; using the safe read")
        db.rollback()
        docs = _safe_read_rows(db, *where)
    return CaseDetail(**summaries[0].model_dump(), documents=docs)

