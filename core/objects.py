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
  
