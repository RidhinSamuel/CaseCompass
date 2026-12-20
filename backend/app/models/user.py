"""User model.

Users own documents and chunks. Every retrieval query is filtered by
`user_id` so a user can never see another user's data via semantic search.
"""
import uuid

from sqlalchemy import BigInteger, Boolean, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Version of this user's set of searchable documents (T-B1-2). Bumped by
    # `app.services.docs_version.bump_docs_version` in the same transaction as every upload,
    # delete, retry and finished ingestion, so it cannot be lost. The query cache puts it in
    # its keys: a cached answer is only reachable while the documents are unchanged.
    docs_version: Mapped[int] = mapped_column(
        BigInteger, default=0, server_default=text("0"), nullable=False
    )

    documents = relationship("Document", back_populates="owner", cascade="all, delete-orphan")
