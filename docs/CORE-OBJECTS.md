I propose we start with DocuCore Core Objects v0.1.

Our first objective is simple:

    Create a runtime capable of storing, interpreting, linking, querying and modifying self-describing Markdown documents.

No ERP yet. No elaborate workflow engine yet. First, make documents intelligent.

1. Define the fundamental objects

I suggest we start with eight objects.
Object	Purpose
Document	The fundamental application object
Schema	Defines document structure
Relationship	Connects documents
Collection	Groups documents
Event	Records something that happened
Action	Defines an operation
Workflow	Defines a sequence of operations
User	Identifies the actor

These are platform-level objects. A customer, invoice or sales order will simply be instances of Document.

That distinction is important.
2. Object 001: Document

Everything starts here.

A document has:

    Unique identity.
    Document type.
    Schema reference.
    Version.
    Structured data.
    Markdown content.
    Relationships.
    Lifecycle status.
    Audit information.

Proposed representation:
yaml

---
id: doc_01J...
type: customer
schema: customer.v1
version: 1
status: active

data:
  name: ACME Corporation
  tax_id: 123456789

relationships:
  - type: has_order
    target: SO-1001
---

# ACME Corporation

Customer information and notes.

A few decisions:

    id never changes.
    type identifies the document class.
    schema identifies the validation contract.
    version increments whenever the document changes.
    data contains machine-readable information.
    relationships contains explicit connections.
    The Markdown body remains freely editable.

We should support both explicit relationships and Obsidian-style [[wikilinks]].
3. Object 002: Schema

Schemas describe document types.

Example:
yaml

---
id: schema.customer.v1
type: schema
version: 1

document_type: customer

properties:
  name:
    type: string
    required: true

  tax_id:
    type: string

  email:
    type: string
    format: email

  credit_limit:
    type: number

  status:
    type: string
    enum:
      - active
      - suspended
      - inactive
---

My recommendation: use JSON Schema as the underlying validation standard, with YAML as its human-friendly representation.

This avoids inventing an entirely new schema language.
4. Object 003: Relationship

Relationships are first-class objects.
yaml

id: rel_001
source: CUST-0001
target: SO-1001
type: has_order
created_at: 2026-12-27T10:00:00Z

Initially, support these generic relationship types:

    references
    contains
    belongs_to
    created_by
    derived_from
    supersedes

Applications can define additional relationship types.
5. Object 004: Collection

Collections provide virtual folders.

For example:
yaml

---
id: collection.invoices
type: collection

name: Invoices

query:
  document_type: invoice
  status: issued

sort:
  field: created_at
  direction: descending
---

This is important because we don't want physical folder organization to constrain the data model.

A document can belong to several collections without being duplicated.
6. Object 005: Event

Events describe things that happened.
json

{
  "id": "evt_001",
  "type": "sales_order.approved",
  "tenant_id": "tenant_001",
  "document_id": "SO-1001",
  "document_version": 3,
  "occurred_at": "2026-12-27T10:00:00Z",
  "payload": {
    "approved_by": "user_001"
  }
}

Events are immutable.

We should distinguish:

    Events: something happened.
    Commands: someone requested something to happen.
    Actions: operations the system can execute.

This distinction will save us considerable trouble later.
7. Object 006: Action

Actions represent executable operations.

Example:
yaml

---
id: action.generate_invoice
type: action

name: Generate Invoice
handler: commerce.generate_invoice

input:
  order_id:
    type: string
    required: true

output:
  invoice_id:
    type: string
---

Notice that the document describes the action, but does not contain executable code.

The runtime maps handler to an approved implementation.
8. Object 007: Workflow

A workflow coordinates actions.
yaml

---
id: workflow.sales_order_approval
type: workflow

trigger:
  event: sales_order.approved

steps:
  - id: invoice
    action: action.generate_invoice

  - id: reserve_stock
    action: action.reserve_inventory

  - id: shipment
    action: action.prepare_shipment
---

The workflow engine manages execution, retries, failures and completion.

Each workflow execution should retain the definition version with which it started.
9. Object 008: User

A user is an authenticated platform actor.
yaml

---
id: user_001
type: user

name: John Smith
email: john@example.com

roles:
  - administrator

status: active
---

Users can own documents, approve operations and participate in workflows.

Tenant isolation and authorization will be enforced by the runtime, not trusted to document metadata.
10. Let's turn these into actual Python objects

I'd use Pydantic v2 for the initial implementation.

Create:
text

docucore/
    core/
        __init__.py
        objects.py

Here is our first implementation:
python

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


def now():
    return datetime.now(timezone.utc)


# -----------------------------------------
# ENUMERATIONS
# -----------------------------------------

class DocumentStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class EventStatus(str, Enum):
    PENDING = "pending"
    PUBLISHED = "published"
    FAILED = "failed"


class UserStatus(str, Enum):
    ACTIVE = "active"
    DISABLED = "disabled"


# -----------------------------------------
# BASE OBJECT
# -----------------------------------------

class CoreObject(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    tenant_id: UUID
    created_at: datetime = Field(default_factory=now)
    updated_at: datetime = Field(default_factory=now)


# -----------------------------------------
# DOCUMENT
# -----------------------------------------

class RelationshipRef(BaseModel):
    type: str
    target: UUID


class Document(CoreObject):
    type: str
    schema_id: str
    schema_version: int = 1

    version: int = 1
    status: DocumentStatus = DocumentStatus.DRAFT

    data: dict[str, Any] = Field(default_factory=dict)
    relationships: list[RelationshipRef] = Field(
        default_factory=list
    )

    content: str = ""


# -----------------------------------------
# SCHEMA
# -----------------------------------------

class DocumentSchema(CoreObject):
    name: str
    document_type: str
    version: int = 1

    json_schema: dict[str, Any]

    description: str = ""


# -----------------------------------------
# RELATIONSHIP
# -----------------------------------------

class Relationship(CoreObject):
    source_id: UUID
    target_id: UUID

    type: str

    metadata: dict[str, Any] = Field(
        default_factory=dict
    )


# -----------------------------------------
# COLLECTION
# -----------------------------------------

class Collection(CoreObject):
    name: str
    description: str = ""

    query: dict[str, Any] = Field(
        default_factory=dict
    )

    sort: dict[str, Any] = Field(
        default_factory=dict
    )


# -----------------------------------------
# EVENT
# -----------------------------------------

class Event(CoreObject):
    type: str

    document_id: UUID
    document_version: int

    payload: dict[str, Any] = Field(
        default_factory=dict
    )

    status: EventStatus = EventStatus.PENDING
    occurred_at: datetime = Field(default_factory=now)


# -----------------------------------------
# ACTION
# -----------------------------------------

class Action(CoreObject):
    name: str
    handler: str

    input_schema: dict[str, Any] = Field(
        default_factory=dict
    )

    output_schema: dict[str, Any] = Field(
        default_factory=dict
    )


# -----------------------------------------
# WORKFLOW
# -----------------------------------------

class WorkflowStep(BaseModel):
    id: str
    action_id: UUID

    parameters: dict[str, Any] = Field(
        default_factory=dict
    )

    async_execution: bool = True


class Workflow(CoreObject):
    name: str
    version: int = 1

    trigger_event: str

    steps: list[WorkflowStep] = Field(
        default_factory=list
    )


# -----------------------------------------
# USER
# -----------------------------------------

class User(CoreObject):
    name: str
    email: str

    roles: list[str] = Field(
        default_factory=list
    )

    status: UserStatus = UserStatus.ACTIVE

This gives us eight initial object definitions and a common identity model.

A few things are deliberately simplified. For example, production document updates will need optimistic concurrency control, and event delivery will need a transactional outbox. We'll implement those in the persistence/runtime layer rather than complicating the initial object definitions.
11. What comes immediately after this?

I suggest the following implementation sequence:
Step	Component	Result
1	Core objects	Done: initial definitions
2	Document repository	Persist and retrieve documents
3	Schema registry	Register and validate schemas
4	Relationship resolver	Resolve wikilinks
5	Document API	CRUD through REST
6	Virtual Vault	Browse documents through a UI
7	Event dispatcher	Publish document events
My proposal for the next implementation

Let's build the Document Repository.

It should expose a very simple interface:
python

repository.create(document)

repository.get(document_id)

repository.update(document)

repository.delete(document_id)

repository.list(
    document_type="customer"
)

The repository should be independent of the database implementation.

That means we can initially use PostgreSQL but potentially introduce other storage adapters later.

One guiding principle: keep the core objects independent of infrastructure.

That's how DocuCore can evolve into a genuinely reusable application platform.

