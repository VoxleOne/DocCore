We're going to implement the DocuCore Document Runtime. This is the component that makes the whole concept work.

I want to establish one important rule:

A document is not just a file. It is a managed, versioned, validated and interconnected business object that happens to have a Markdown representation.

The runtime must manage its entire lifecycle.

1. What we're building now

Our first functional release will support:

    Creating documents from registered schemas.
    Reading documents by ID.
    Updating documents.
    Maintaining immutable revisions.
    Validating document data.
    Resolving relationships.
    Generating events.
    Searching documents.
    Retrieving document history.

We'll use:

    Python 3.12+
    FastAPI
    Pydantic v2
    PostgreSQL
    SQLAlchemy 2
    JSON Schema

We'll keep the runtime modular, but deploy it initially as one application.
2. First, fix the core model

Before implementing persistence, I want to make three adjustments to our previous model.

    Document IDs should be globally unique and independent of human-readable business IDs.
    Document revisions must preserve the complete serialized document.
    Updates must use optimistic concurrency control to prevent one user overwriting another user's changes.

For example:
text

Internal ID:  019b...
Business ID:  SO-1001
Document type: sales_order
Version: 4

This distinction will be important throughout the platform.
3. Implement the persistence layer

Create docucore/storage/database.py.

We'll use SQLAlchemy 2 with PostgreSQL JSONB support.
python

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


DATABASE_URL = (
    "postgresql+psycopg://docucore:docucore"
    "@localhost:5432/docucore"
)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)

Notice the OutboxRecord.

This is important. When a document is modified, its event is saved in the same database transaction. A separate dispatcher will publish pending events to NATS.

We avoid the classic problem of saving a document successfully but losing its event because the application crashed.
4. Markdown serialization

Create docucore/documents/serializer.py.
python

import yaml


def serialize_document(
    document_id,
    document_type,
    schema_id,
    schema_version,
    version,
    status,
    title,
    data,
    content
):
    frontmatter = {
        "id": str(document_id),
        "type": document_type,
        "schema": str(schema_id),
        "schema_version": schema_version,
        "version": version,
        "status": status,
        "title": title,
        "data": data,
    }

    header = yaml.safe_dump(
        frontmatter,
        sort_keys=False,
        allow_unicode=True
    )

    return f"---\n{header}---\n\n{content}"

This gives us a portable Markdown representation.

The JSONB data column is an indexed projection, not an independent editable source of truth.

When reading a document, we can expose both the structured representation and the original Markdown.
5. The Document Manager — the actual engine

Now we're getting somewhere.

Create docucore/documents/manager.py.

This is our first genuinely important business component.
python

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from jsonschema import Draft202012Validator

from docucore.storage.database import (
    engine,
    DocumentRecord,
    DocumentRevisionRecord,
    SchemaRecord,
    OutboxRecord,
)

from docucore.documents.serializer import (
    serialize_document
)


class DocumentError(Exception):
    pass


class DocumentNotFound(DocumentError):
    pass


class SchemaNotFound(DocumentError):
    pass


class VersionConflict(DocumentError):
    pass


class ValidationError(DocumentError):
    pass


class DocumentManager:

    def __init__(self, database_engine=engine):
        self.engine = database_engine

    # -----------------------------------------
    # SCHEMA REGISTRATION
    # -----------------------------------------

    def register_schema(
        self,
        tenant_id: UUID,
        document_type: str,
        version: int,
        definition: dict
    ):

        Draft202012Validator.check_schema(definition)

        with Session(self.engine) as session:
            with session.begin():

                record = SchemaRecord(
                    tenant_id=tenant_id,
                    document_type=document_type,
                    version=version,
                    definition=definition
                )

                session.add(record)
                session.flush()

                return record.id

    # -----------------------------------------
    # SCHEMA LOOKUP
    # -----------------------------------------

    def _get_schema(
        self,
        session,
        tenant_id,
        document_type,
        version
    ):

        statement = select(SchemaRecord).where(
            SchemaRecord.tenant_id == tenant_id,
            SchemaRecord.document_type == document_type,
            SchemaRecord.version == version
        )

        schema = session.scalar(statement)

        if schema is None:
            raise SchemaNotFound(
                f"Schema not found: {document_type}.v{version}"
            )

        return schema

    # -----------------------------------------
    # VALIDATION
    # -----------------------------------------

    def _validate(self, schema, data):

        validator = Draft202012Validator(
            schema.definition
        )

        errors = list(validator.iter_errors(data))

        if errors:
            details = [
                {
                    "path": list(error.path),
                    "message": error.message
                }
                for error in errors
            ]

            raise ValidationError(details)

    # -----------------------------------------
    # CREATE DOCUMENT
    # -----------------------------------------

    def create(
        self,
        tenant_id: UUID,
        document_type: str,
        data: dict,
        content: str = "",
        title: str = "",
        business_key: str | None = None,
        schema_version: int = 1
    ):

        with Session(self.engine) as session:
            with session.begin():

                schema = self._get_schema(
                    session,
                    tenant_id,
                    document_type,
                    schema_version
                )

                self._validate(schema, data)

                document = DocumentRecord(
                    tenant_id=tenant_id,
                    document_type=document_type,
                    schema_id=schema.id,
                    schema_version=schema_version,
                    business_key=business_key,
                    version=1,
                    status="draft",
                    title=title,
                    data=data,
                    markdown=""
                )

                session.add(document)
                session.flush()

                document.markdown = serialize_document(
                    document.id,
                    document.document_type,
                    document.schema_id,
                    document.schema_version,
                    document.version,
                    document.status,
                    document.title,
                    document.data,
                    content
                )

                revision = DocumentRevisionRecord(
                    tenant_id=tenant_id,
                    document_id=document.id,
                    version=1,
                    markdown=document.markdown,
                    change_summary="Document created"
                )

                event = OutboxRecord(
                    tenant_id=tenant_id,
                    event_type="document.created",
                    aggregate_id=document.id,
                    payload={
                        "document_id": str(document.id),
                        "document_type": document_type,
                        "version": 1
                    }
                )

                session.add(revision)
                session.add(event)

                session.flush()

                return {
                    "id": document.id,
                    "version": document.version,
                    "type": document.document_type
                }

    # -----------------------------------------
    # GET DOCUMENT
    # -----------------------------------------

    def get(
        self,
        tenant_id: UUID,
        document_id: UUID
    ):

        with Session(self.engine) as session:

            statement = select(DocumentRecord).where(
                DocumentRecord.id == document_id,
                DocumentRecord.tenant_id == tenant_id,
                DocumentRecord.status != "deleted"
            )

            document = session.scalar(statement)

            if document is None:
                raise DocumentNotFound(str(document_id))

            return {
                "id": document.id,
                "type": document.document_type,
                "business_key": document.business_key,
                "schema_id": document.schema_id,
                "version": document.version,
                "status": document.status,
                "title": document.title,
                "data": document.data,
                "markdown": document.markdown,
                "created_at": document.created_at,
                "updated_at": document.updated_at
            }

    # -----------------------------------------
    # UPDATE DOCUMENT
    # -----------------------------------------

    def update(
        self,
        tenant_id: UUID,
        document_id: UUID,
        expected_version: int,
        changes: dict,
        change_summary: str = ""
    ):

        with Session(self.engine) as session:
            with session.begin():

                statement = select(
                    DocumentRecord
                ).where(
                    DocumentRecord.id == document_id,
                    DocumentRecord.tenant_id == tenant_id
                ).with_for_update()

                document = session.scalar(statement)

                if document is None:
                    raise DocumentNotFound(str(document_id))

                if document.status == "deleted":
                    raise DocumentError(
                        "Cannot update deleted document"
                    )

                if document.version != expected_version:
                    raise VersionConflict(
                        f"Expected version {expected_version}; "
                        f"found {document.version}"
                    )

                schema = self._get_schema(
                    session,
                    tenant_id,
                    document.document_type,
                    document.schema_version
                )

                new_data = changes.get(
                    "data",
                    document.data
                )

                self._validate(schema, new_data)

                new_content = changes.get(
                    "content",
                    self._extract_content(document.markdown)
                )

                new_title = changes.get(
                    "title",
                    document.title
                )

                new_status = changes.get(
                    "status",
                    document.status
                )

                document.version += 1
                document.data = new_data
                document.title = new_title
                document.status = new_status

                document.markdown = serialize_document(
                    document.id,
                    document.document_type,
                    document.schema_id,
                    document.schema_version,
                    document.version,
                    document.status,
                    document.title,
                    document.data,
                    new_content
                )

                revision = DocumentRevisionRecord(
                    tenant_id=tenant_id,
                    document_id=document.id,
                    version=document.version,
                    markdown=document.markdown,
                    change_summary=change_summary
                )

                event = OutboxRecord(
                    tenant_id=tenant_id,
                    event_type="document.updated",
                    aggregate_id=document.id,
                    payload={
                        "document_id": str(document.id),
                        "document_type": document.document_type,
                        "version": document.version
                    }
                )

                session.add(revision)
                session.add(event)

                session.flush()

                return {
                    "id": document.id,
                    "version": document.version
                }

    # -----------------------------------------
    # MARKDOWN BODY EXTRACTION
    # -----------------------------------------

    @staticmethod
    def _extract_content(markdown):

        parts = markdown.split("---", 2)

        if len(parts) == 3:
            return parts[2].strip()

        return markdown

    # -----------------------------------------
    # DOCUMENT HISTORY
    # -----------------------------------------

    def get_history(
        self,
        tenant_id: UUID,
        document_id: UUID
    ):

        with Session(self.engine) as session:

            statement = select(
                DocumentRevisionRecord
            ).where(
                DocumentRevisionRecord.document_id == document_id,
                DocumentRevisionRecord.tenant_id == tenant_id
            ).order_by(
                DocumentRevisionRecord.version.desc()
            )

            revisions = session.scalars(statement).all()

            return [
                {
                    "version": item.version,
                    "markdown": item.markdown,
                    "change_summary": item.change_summary,
                    "created_at": item.created_at
                }
                for item in revisions
            ]

A note about this first implementation: the update method uses PostgreSQL row locking, so simultaneous updates to the same document are serialized. The version check then rejects stale edits rather than silently overwriting them.

We will add explicit deletion, archival and schema migration operations separately.
6. Expose the runtime through REST

Create docucore/api/routes.py.

We want the frontend, integrations and future AI agents to use exactly the same document operations.
python

from uuid import UUID
from typing import Any

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from docucore.documents.manager import (
    DocumentManager,
    DocumentNotFound,
    SchemaNotFound,
    VersionConflict,
    ValidationError,
    DocumentError
)


router = APIRouter(prefix="/api/v1", tags=["Documents"])

manager = DocumentManager()


class CreateDocumentRequest(BaseModel):
    document_type: str
    schema_version: int = 1
    business_key: str | None = None
    title: str = ""
    data: dict[str, Any] = Field(default_factory=dict)
    content: str = ""


class UpdateDocumentRequest(BaseModel):
    expected_version: int
    changes: dict[str, Any]
    change_summary: str = ""


def get_tenant(x_tenant_id: UUID) -> UUID:
    return x_tenant_id


@router.post("/documents")
def create_document(
    request: CreateDocumentRequest,
    x_tenant_id: UUID = Header(...)
):
    try:
        return manager.create(
            tenant_id=x_tenant_id,
            document_type=request.document_type,
            schema_version=request.schema_version,
            business_key=request.business_key,
            title=request.title,
            data=request.data,
            content=request.content
        )

    except (SchemaNotFound, ValidationError) as exc:
        raise HTTPException(422, str(exc))

    except Exception as exc:
        raise HTTPException(400, str(exc))


@router.get("/documents/{document_id}")
def get_document(
    document_id: UUID,
    x_tenant_id: UUID = Header(...)
):
    try:
        return manager.get(x_tenant_id, document_id)

    except DocumentNotFound:
        raise HTTPException(404, "Document not found")


@router.patch("/documents/{document_id}")
def update_document(
    document_id: UUID,
    request: UpdateDocumentRequest,
    x_tenant_id: UUID = Header(...)
):
    try:
        return manager.update(
            tenant_id=x_tenant_id,
            document_id=document_id,
            expected_version=request.expected_version,
            changes=request.changes,
            change_summary=request.change_summary
        )

    except DocumentNotFound:
        raise HTTPException(404, "Document not found")

    except VersionConflict as exc:
        raise HTTPException(409, str(exc))

    except ValidationError as exc:
        raise HTTPException(422, str(exc))

    except DocumentError as exc:
        raise HTTPException(400, str(exc))


@router.get("/documents/{document_id}/history")
def document_history(
    document_id: UUID,
    x_tenant_id: UUID = Header(...)
):
    return manager.get_history(
        x_tenant_id,
        document_id
    )

The tenant header is only a development convenience. In production, the tenant must be derived from the authenticated user's verified identity, never trusted directly from a request header.
7. Bootstrap the application

Create docucore/main.py.
python

from fastapi import FastAPI

from docucore.api.routes import router
from docucore.storage.database import Base, engine

app = FastAPI(
    title="DocuCore",
    description="Document-Native Application Platform",
    version="0.1.0"
)

# Development only. Use Alembic migrations in production.
Base.metadata.create_all(bind=engine)

app.include_router(router)


@app.get("/")
def root():
    return {
        "name": "DocuCore",
        "version": "0.1.0",
        "status": "running"
    }

8. Install and run

Requirements:
text

fastapi
uvicorn[standard]
sqlalchemy>=2.0
psycopg[binary]
pydantic[email]>=2.0
jsonschema
pyyaml

Install:
bash

pip install -r requirements.txt

Start PostgreSQL, create the docucore database and configure the connection string.

Then:
bash

uvicorn docucore.main:app --reload

API documentation:

http://localhost:8000/docs
9. Let's test with an actual business object

Before building more infrastructure, let's create our first schema.

Create examples/seed.py:
python

from uuid import uuid4

from docucore.documents.manager import DocumentManager

tenant_id = uuid4()

manager = DocumentManager()

customer_schema = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "tax_id": {"type": "string"},
        "email": {"type": "string"},
        "credit_limit": {"type": "number"},
        "status": {
            "type": "string",
            "enum": ["active", "suspended", "inactive"]
        }
    },
    "required": ["name"],
    "additionalProperties": False
}

schema_id = manager.register_schema(
    tenant_id=tenant_id,
    document_type="customer",
    version=1,
    definition=customer_schema
)

customer = manager.create(
    tenant_id=tenant_id,
    document_type="customer",
    business_key="CUST-0001",
    title="ACME Corporation",
    data={
        "name": "ACME Corporation",
        "tax_id": "123456789",
        "email": "contact@acme.com",
        "credit_limit": 50000,
        "status": "active"
    },
    content="# ACME Corporation\n\nImportant customer."
)

print(customer)
print("Tenant ID:", tenant_id)

The tenant ID must be retained when accessing this document.

We can now create a customer using a schema without writing customer-specific application code.
10. What we have achieved

Our first vertical slice now looks like this:
text

           REST API
              |
              v
       DOCUMENT MANAGER
              |
       +------+------+
       |      |      |
       v      v      v
    SCHEMA  DOCUMENT REVISION
   VALIDATOR STORAGE HISTORY
              |
              v
          POSTGRESQL
              |
       +------+------+
       |             |
       v             v
   DOCUMENTS       OUTBOX

We have the beginnings of:

    Schema-driven documents.
    Markdown serialization.
    Multi-tenant storage.
    Document versioning.
    Optimistic concurrency.
    Transactional event recording.
    REST access.

This is a meaningful starting point.
11. What I want to build next

I'd prioritize these components:
Priority	Component	Why
1	Relationship Manager	Makes documents interconnected
2	Schema Registry improvements	Makes document types extensible
3	Query Engine	Makes documents searchable
4	Outbox Dispatcher	Activates asynchronous processing
5	Virtual Vault	Makes the platform usable
6	Workflow Engine	Automates business processes

My preference is to tackle the Relationship Manager next.

I want to be able to write:
markdown

# Sales Order SO-1001

Customer: [[CUST-0001]]

Products:
- [[PROD-0001]]
- [[PROD-0002]]

Invoice: [[INV-1001]]

And have DocuCore automatically resolve those references, maintain backlinks and expose the resulting graph through an API.

That is when this starts becoming something genuinely different from a conventional database-backed application.

One engineering precaution: this is our first implementation prototype, not production-ready infrastructure. Before deploying it with real business data, we'll need migrations, authenticated tenant isolation, stricter lifecycle validation, audit protections and automated tests.

Let's keep the momentum. The next milestone should make the documents understand each other.
