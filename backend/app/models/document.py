"""Document model — represents an uploaded legal document.

Ingestion status is tracked here so the UI can show progress:
`pending` -> `processing` -> `ready` (or `failed`).
"""
import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.chunk_meta import PERMISSION_PRIVATE, PERMISSIONS, SOURCE_PASTE, SOURCES
from app.db.base import Base, TimestampMixin
from app.workers.ingest_meta import meta_dict, public_failure_reason, valid_extraction


class Document(Base, TimestampMixin):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    # Every document is owned by exactly one user; workers propagate this
    # onto every chunk to enforce retrieval isolation.
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    case_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    source_filename: Mapped[str | None] = mapped_column(String(512), nullable=True)
    mime_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="pending", index=True, nullable=False
    )
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    doc_metadata: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    # CC-034: the worker copies these three onto every chunk of the document.
    # `permissions`: `private` is the only value (see core/chunk_meta.py); `tags`: free labels
    # normalised by `core/text_safety.clean_tags`; `source`: `upload` (PDF) or `paste` (text).
    permissions: Mapped[str] = mapped_column(
        String(16), default=PERMISSION_PRIVATE, server_default=PERMISSION_PRIVATE, nullable=False
    )
    tags: Mapped[list[str]] = mapped_column(
        ARRAY(Text), default=list, server_default=text("'{}'"), nullable=False
    )
    source: Mapped[str] = mapped_column(
        String(16), default=SOURCE_PASTE, server_default=SOURCE_PASTE, nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "permissions IN (" + ", ".join(f"'{p}'" for p in PERMISSIONS) + ")",
            name="ck_documents_permissions",
        ),
        CheckConstraint(
            "source IN (" + ", ".join(f"'{v}'" for v in SOURCES) + ")", name="ck_documents_source"
        ),
    )

    owner = relationship("User", back_populates="documents")

    chunks = relationship(
        "DocumentChunk", back_populates="document", cascade="all, delete-orphan"
    )

    @property
    def extraction(self) -> dict | None:
        """Per-page PDF extraction report, if this document came from a PDF."""
        return valid_extraction(meta_dict(self.doc_metadata).get("extraction"))

    @property
    def failure_reason(self) -> str | None:
        """Short, fixed-text reason when `status == "failed"` (no internals); else None."""
        return public_failure_reason(self.status, self.doc_metadata)
