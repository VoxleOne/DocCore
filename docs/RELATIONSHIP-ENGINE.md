Let's continue. We're now moving into one of the most important capabilities of DocuCore: making documents understand their relationships automatically.

This is where the Obsidian inspiration becomes a real application-platform capability.
DocuCore — Milestone 2: Relationship Engine

Our objective is to make every document part of an interconnected graph.

For example, given these documents:
text

CUST-0001  ACME Corporation
    |
    +---- SO-1001  Sales Order
                |
                +---- PROD-0001  Product A
                |
                +---- PROD-0002  Product B
                |
                +---- INV-1001   Invoice

DocuCore should automatically understand these connections.

A user shouldn't need to manually maintain two sets of relationships.

If an invoice references an order, the platform should automatically know that the order is referenced by that invoice.
1. Establish relationship semantics

Let's define our initial relationship vocabulary.
Relationship	Meaning	Inverse
belongs_to	Belongs to another document	has_member
references	References another document	referenced_by
contains	Contains another document	contained_in
derived_from	Created from another document	source_of
supersedes	Replaces another document	superseded_by
created_by	Created by another object	created
has_order	Customer has an order	belongs_to_customer
has_invoice	Order has an invoice	belongs_to_order

We should support application-specific relationship types as well.

One important distinction: relationships are directed. The inverse relationship is a convenient navigation representation, not necessarily a second independently stored relationship.
2. Database object

Add this to docucore/storage/database.py:
python

from sqlalchemy import String, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column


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
        ),
    )

For production, we will use Alembic migrations rather than relying on create_all.

Also, tenant-consistent foreign keys and tenant-scoped access must be enforced, not just assumed by the application.
3. The Relationship Manager

Let's create:

docucore/relationships/resolver.py

This component will:

    Parse Markdown wikilinks.
    Identify referenced documents.
    Resolve references within the current tenant.
    Create relationship records.
    Maintain backlinks.
    Detect unresolved references.
    Prevent cross-tenant relationships.

We'll support Obsidian syntax:
markdown

[[CUST-0001]]

[[CUST-0001|ACME Corporation]]

[[CUST-0001#Commercial Information]]

[[SO-1001]]

Initially, we will resolve links using business keys. Later, we can support aliases and UUID-based references.
python

import re

from sqlalchemy import select, delete
from sqlalchemy.orm import Session

from docucore.storage.database import (
    DocumentRecord,
    RelationshipRecord
)


WIKILINK_PATTERN = re.compile(
    r"(?<!!)\[\[([^\]]+)\]\]"
)


class RelationshipResolver:

    def __init__(self, session: Session):
        self.session = session

    # -----------------------------------------
    # EXTRACT WIKILINKS
    # -----------------------------------------

    def extract_links(self, markdown: str) -> list[str]:

        results = []

        for match in WIKILINK_PATTERN.findall(markdown):

            target = match.split("|")[0]
            target = target.split("#")[0]
            target = target.strip()

            if target and target not in results:
                results.append(target)

        return results

    # -----------------------------------------
    # RESOLVE BUSINESS KEY
    # -----------------------------------------

    def resolve(
        self,
        tenant_id,
        business_key: str
    ):

        statement = select(DocumentRecord).where(
            DocumentRecord.tenant_id == tenant_id,
            DocumentRecord.business_key == business_key,
            DocumentRecord.status != "deleted"
        )

        return self.session.scalar(statement)

    # -----------------------------------------
    # SYNCHRONIZE DOCUMENT LINKS
    # -----------------------------------------

    def synchronize(
        self,
        document: DocumentRecord
    ):

        links = self.extract_links(document.markdown)

        # Remove previously generated wikilink relationships.
        self.session.execute(
            delete(RelationshipRecord).where(
                RelationshipRecord.tenant_id == document.tenant_id,
                RelationshipRecord.source_id == document.id,
                RelationshipRecord.relationship_type == "references"
            )
        )

        resolved = []
        unresolved = []

        for target_key in links:

            target = self.resolve(
                document.tenant_id,
                target_key
            )

            if target is None:
                unresolved.append(target_key)
                continue

            if target.id == document.id:
                continue

            relationship = RelationshipRecord(
                tenant_id=document.tenant_id,
                source_id=document.id,
                target_id=target.id,
                relationship_type="references"
            )

            self.session.add(relationship)

            resolved.append({
                "target_id": str(target.id),
                "business_key": target_key
            })

        return {
            "resolved": resolved,
            "unresolved": unresolved
        }

    # -----------------------------------------
    # GET OUTGOING RELATIONSHIPS
    # -----------------------------------------

    def outgoing(
        self,
        tenant_id,
        document_id
    ):

        statement = select(
            RelationshipRecord
        ).where(
            RelationshipRecord.tenant_id == tenant_id,
            RelationshipRecord.source_id == document_id
        )

        return self.session.scalars(statement).all()

    # -----------------------------------------
    # GET BACKLINKS
    # -----------------------------------------

    def backlinks(
        self,
        tenant_id,
        document_id
    ):

        statement = select(
            RelationshipRecord
        ).where(
            RelationshipRecord.tenant_id == tenant_id,
            RelationshipRecord.target_id == document_id
        )

        return self.session.scalars(statement).all()

One deliberate simplification: this first resolver stores successfully resolved links. Unresolved links remain in the Markdown and can be resolved when their target documents are created.

We will later add a dedicated link index so unresolved references can also be queried efficiently.
4. Connect the Relationship Manager to Document Manager

This is important. We don't want users to call the relationship resolver manually.

The Document Manager should automatically synchronize relationships whenever a document is created or updated.

In manager.py, import:
python

from docucore.relationships.resolver import (
    RelationshipResolver
)

In the create() method, immediately after assigning the Markdown and before committing:
python

resolver = RelationshipResolver(session)

link_result = resolver.synchronize(document)

In the update() method, do the same after generating the new Markdown:
python

resolver = RelationshipResolver(session)

link_result = resolver.synchronize(document)

Because these operations happen inside the existing database transaction, document modifications and relationship updates commit together.

We should also add an event to the outbox when relationships change:
python

session.add(
    OutboxRecord(
        tenant_id=tenant_id,
        event_type="document.relationships_updated",
        aggregate_id=document.id,
        payload={
            "document_id": str(document.id),
            "resolved": link_result["resolved"],
            "unresolved": link_result["unresolved"]
        }
    )
)

5. Expose relationships through the API

Add these endpoints to api/routes.py.
python

from sqlalchemy.orm import Session
from fastapi import Depends

from docucore.storage.database import engine
from docucore.relationships.resolver import RelationshipResolver


def get_session():
    with Session(engine) as session:
        yield session


@router.get("/documents/{document_id}/links")
def get_document_links(
    document_id: UUID,
    x_tenant_id: UUID = Header(...),
    session: Session = Depends(get_session)
):
    resolver = RelationshipResolver(session)

    links = resolver.outgoing(
        x_tenant_id,
        document_id
    )

    return [
        {
            "target_id": str(link.target_id),
            "type": link.relationship_type
        }
        for link in links
    ]


@router.get("/documents/{document_id}/backlinks")
def get_document_backlinks(
    document_id: UUID,
    x_tenant_id: UUID = Header(...),
    session: Session = Depends(get_session)
):
    resolver = RelationshipResolver(session)

    links = resolver.backlinks(
        x_tenant_id,
        document_id
    )

    return [
        {
            "source_id": str(link.source_id),
            "type": link.relationship_type
        }
        for link in links
    ]

For production, these endpoints should also verify that the requested document exists and is accessible to the authenticated user.
6. Let's demonstrate the result

Suppose we create three documents.

Customer:
markdown

# ACME Corporation

Customer of DocuCore.

Business key: CUST-0001

Sales order:
markdown

# Sales Order SO-1001

Customer: [[CUST-0001]]

Products:
- [[PROD-0001]]
- [[PROD-0002]]

Business key: SO-1001

Product:
markdown

# Product A

SKU: PROD-0001

Business key: PROD-0001

The resulting graph becomes:
text

          CUST-0001
               |
               | references
               |
            SO-1001
             /   \
            /     \
           v       v
      PROD-0001  PROD-0002

If you open CUST-0001, the backlinks endpoint returns SO-1001.

If you open SO-1001, the outgoing links endpoint returns the customer and products.

That's our first functioning knowledge graph.
7. An important improvement: automatic link resolution

There's one issue we should address before calling the relationship engine mature.

Imagine that a sales order references:
markdown

Customer: [[CUST-0001]]

But the customer hasn't been created yet.

The relationship remains unresolved.

Later, someone creates CUST-0001.

Ideally, DocuCore should automatically discover and resolve the outstanding reference.

I propose an additional component:

Link Indexer

Its responsibility:

    Index all wikilinks.
    Maintain unresolved references.
    Detect newly created target documents.
    Resolve pending references.
    Publish relationship-change events.

This is better than repeatedly scanning every Markdown document.

We should introduce a document_links table with:

    tenant_id
    source_id
    target_id (nullable until resolved)
    target_key
    link_type
    resolved_at

This also allows us to distinguish a document's original Markdown references from its resolved graph relationships.
8. Next: implement the Link Indexer

Add this model to storage/database.py:
python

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

Now create relationships/indexer.py:
python

from datetime import datetime, timezone

from sqlalchemy import select, delete

from docucore.storage.database import (
    DocumentRecord,
    DocumentLinkRecord
)

from docucore.relationships.resolver import (
    RelationshipResolver
)


class LinkIndexer:

    def __init__(self, session):
        self.session = session
        self.resolver = RelationshipResolver(session)

    def index(self, document):

        links = self.resolver.extract_links(
            document.markdown
        )

        self.session.execute(
            delete(DocumentLinkRecord).where(
                DocumentLinkRecord.tenant_id == document.tenant_id,
                DocumentLinkRecord.source_id == document.id
            )
        )

        results = []

        for key in links:

            target = self.resolver.resolve(
                document.tenant_id,
                key
            )

            record = DocumentLinkRecord(
                tenant_id=document.tenant_id,
                source_id=document.id,
                target_id=target.id if target else None,
                target_key=key,
                link_type="wikilink",
                resolved_at=(
                    datetime.now(timezone.utc)
                    if target else None
                )
            )

            self.session.add(record)

            results.append({
                "target": key,
                "resolved": target is not None
            })

        return results

    def resolve_pending(self, tenant_id, target_key):

        target = self.resolver.resolve(
            tenant_id,
            target_key
        )

        if target is None:
            return 0

        statement = select(
            DocumentLinkRecord
        ).where(
            DocumentLinkRecord.tenant_id == tenant_id,
            DocumentLinkRecord.target_key == target_key,
            DocumentLinkRecord.target_id.is_(None)
        )

        pending = self.session.scalars(statement).all()

        for link in pending:
            link.target_id = target.id
            link.resolved_at = datetime.now(timezone.utc)

        return len(pending)

Now, when a document is created, we can index its links. When another document is subsequently created, we can resolve references that were previously pending.

For this first version, call index() inside the document creation/update transaction and resolve_pending() when a new document is created.
9. Where we are now

Our platform has acquired an important capability.
Capability	Status
Document objects	Implemented
Schema validation	Implemented
Markdown serialization	Implemented
Document persistence	Implemented
Version history	Implemented
Optimistic concurrency	Implemented
Transactional outbox	Implemented
Wikilink extraction	Implemented
Relationship resolution	Implemented
Backlinks	Implemented
Unresolved link indexing	Initial implementation

These are prototype implementations; we still need automated integration tests and migrations before treating them as production-ready.
10. My next move: the Query Engine

Now I want to introduce something that could make DocuCore particularly powerful.

Imagine being able to ask:
python

documents = runtime.query(
    type="invoice",
    filters={
        "status": "issued",
        "data.customer": "CUST-0001"
    },
    order_by="created_at",
    limit=50
)

Or:
python

runtime.query(
    type="sales_order",
    related_to="CUST-0001",
    relationship="references"
)

This would allow applications to construct dynamic views without creating custom database queries for every document type.

Eventually, a collection could be defined as:
yaml

---
type: collection
name: Outstanding Invoices

query:
  document_type: invoice
  filters:
    status: issued
    data.payment_status: outstanding

sort:
  field: created_at
  direction: ascending
---

The interface would automatically display outstanding invoices.

This is an important milestone: once we have documents, schemas, relationships and a query engine, we have the foundations of a generic application runtime.

My proposed next component is therefore the DocuCore Query Engine, followed by the first browser-based Vault interface.

We're getting closer to the original vision: an application that emerges from documents rather than being programmed screen by screen.