"""DocumentChunk — a chunked, embedded piece of a document.

Every chunk carries user_id and case_id so hybrid retrieval can filter
by user before doing vector similarity. This is the enforcement point
for per-user isolation.
"""
import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.chunk_meta import PERMISSION_PRIVATE, PERMISSIONS, SOURCE_PASTE, SOURCES
from app.core.config import settings
from app.db.base import Base, TimestampMixin


class DocumentChunk(Base, TimestampMixin):
    __tablename__ = "document_chunks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    # Denormalized user_id / case_id for fast metadata-filtered retrieval.
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), index=True, nullable=False
    )
    case_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)

    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(
        Vector(settings.embedding_dim), nullable=False
    )
    chunk_metadata: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)

    # CC-034, copied from the document by the ingest worker. `permissions` is enforced in the
    # retrieval SQL (only `private` chunks of the asking user are visible); `tags` are free
    # labels (GIN index, used by the optional tag filter); `source` is `upload` or `paste`.
    permissions: Mapped[str] = mapped_column(
        String(16), default=PERMISSION_PRIVATE, server_default=PERMISSION_PRIVATE, nullable=False
    )
    tags: Mapped[list[str]] = mapped_column(
        ARRAY(Text), default=list, server_default=text("'{}'"), nullable=False
    )
    source: Mapped[str] = mapped_column(
        String(16), default=SOURCE_PASTE, server_default=SOURCE_PASTE, nullable=False
    )

    document = relationship("Document", back_populates="chunks")

    __table_args__ = (
        # One chunk per (document, index): re-processing a document cannot duplicate chunks.
        UniqueConstraint("document_id", "chunk_index", name="uq_chunks_document_chunk_index"),
        # Composite index accelerates user-scoped retrieval.
        Index("ix_chunks_user_case", "user_id", "case_id"),
        Index("ix_chunks_tags", "tags", postgresql_using="gin"),
        # A new permission or source value needs a migration that extends these checks.
        CheckConstraint(
            "permissions IN (" + ", ".join(f"'{p}'" for p in PERMISSIONS) + ")",
            name="ck_chunks_permissions",
        ),
        CheckConstraint(
            "source IN (" + ", ".join(f"'{v}'" for v in SOURCES) + ")", name="ck_chunks_source"
        ),
    )
