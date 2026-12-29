
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    String, Text, Integer, DateTime,
    ForeignKey, UniqueConstraint, Index
)
from sqlalchemy.dialects.postgresql import (
    UUID, JSONB
)
from sqlalchemy.orm import (
    DeclarativeBase, Mapped, mapped_column
)
from sqlalchemy import create_engine


def utcnow():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class DocumentRecord(Base):
    __tablename__ = "documents"

    id: Mapped[object] = mapped_column(
        UUID(as_uuid=True), primary_key=True,
        default=uuid4
    )
    
    tenant_id: Mapped[object] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    
    document_type: Mapped[str] = mapped_column(
        String(100), nullable=False
    )
    
    schema_id: Mapped[object] = mapped_column(
        UUID(as_uuid=True), nullable=False
    )
    
    schema_version: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    
    business_key: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1
    )
    
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="draft"
    )
    
    title: Mapped[str] = mapped_column(
        String(500), nullable=False, default=""
    )
    
    # Canonical document representation
    markdown: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    
    # Indexed projection of Markdown frontmatter
    data: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        nullable=False
    )
    
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        nullable=False
    )
    
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "business_key",
            name="uq_document_business_key"
        ),
        Index(
            "ix_documents_type",
            "tenant_id",
            "document_type"
        ),
    )


class DocumentRevisionRecord(Base):
    __tablename__ = "document_revisions"

    id: Mapped[object] = mapped_column(
        UUID(as_uuid=True), primary_key=True,
        default=uuid4
    )
    
    tenant_id: Mapped[object] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    
    document_id: Mapped[object] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("documents.id"),
        nullable=False
    )
    
    version: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    
    markdown: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    
    change_summary: Mapped[str] = mapped_column(
        Text, default=""
    )
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        nullable=False
    )
    
    __table_args__ = (
        UniqueConstraint(
            "document_id",
            "version",
            name="uq_document_revision"
        ),
    )


class SchemaRecord(Base):
    __tablename__ = "document_schemas"

    id: Mapped[object] = mapped_column(
        UUID(as_uuid=True), primary_key=True,
        default=uuid4
    )
    
    tenant_id: Mapped[object] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    
    document_type: Mapped[str] = mapped_column(
        String(100), nullable=False
    )
    
    version: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    
    definition: Mapped[dict] = mapped_column(
        JSONB, nullable=False
    )
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        nullable=False
    )
    
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "document_type",
            "version",
            name="uq_schema_version"
        ),
    )


class OutboxRecord(Base):
    __tablename__ = "outbox"

    id: Mapped[object] = mapped_column(
        UUID(as_uuid=True), primary_key=True,
        default=uuid4
    )
    
    tenant_id: Mapped[object] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    
    event_type: Mapped[str] = mapped_column(
        String(150), nullable=False
    )
    
    aggregate_id: Mapped[object] = mapped_column(
        UUID(as_uuid=True), nullable=False
    )
    
    payload: Mapped[dict] = mapped_column(
        JSONB, nullable=False
    )
    
    status: Mapped[str] = mapped_column(
        String(30), default="pending", nullable=False
    )
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        nullable=False
    )


class RelationshipRecord(Base):

    __tablename__ = "relationships"
    
    id: Mapped[object] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid4
    )
    
    tenant_id: Mapped[object] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True
    )
    
    source_id: Mapped[object] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("documents.id"),
        nullable=False
    )
    
    target_id: Mapped[object] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("documents.id"),
        nullable=False
    )
    
    relationship_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        nullable=False
    )
    
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "source_id",
            "target_id",
            "relationship_type",
            name="uq_relationship"
        )
    )

class DocumentLinkRecord(Base):

    __tablename__ = "document_links"
    
    id: Mapped[object] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid4
    )
    
    tenant_id: Mapped[object] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True
    )
    
    source_id: Mapped[object] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("documents.id"),
        nullable=False
    )
    
    target_id: Mapped[object | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("documents.id"),
        nullable=True
    )
    
    target_key: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )
    
    link_type: Mapped[str] = mapped_column(
        String(50),
        default="wikilink"
    )
    
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "source_id",
            "target_key",
            name="uq_document_link"
        ),
    )


DATABASE_URL = (
    "postgresql+psycopg://docucore:docucore"
    "@localhost:5432/docucore"
)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)
