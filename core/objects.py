from __future__ import annotations
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    EmailStr,
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# =====================================================
# ENUMERATIONS
# =====================================================

class DocumentStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"
    DELETED = "deleted"


class EventStatus(str, Enum):
    PENDING = "pending"
    PUBLISHED = "published"
    FAILED = "failed"


class WorkflowStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    DISABLED = "disabled"


class ExecutionStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    WAITING = "waiting"


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class UserStatus(str, Enum):
    ACTIVE = "active"
    DISABLED = "disabled"


class ActionStatus(str, Enum):
    ACTIVE = "active"
    DISABLED = "disabled"


# =====================================================
# BASE OBJECT
# =====================================================

class CoreObject(BaseModel):

    model_config = ConfigDict(
        validate_assignment=True,
        extra="forbid",
    )
    
    id: UUID = Field(default_factory=uuid4)
    
    tenant_id: UUID
    
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)
    
    created_by: UUID | None = None
    updated_by: UUID | None = None
    
    metadata: dict[str, Any] = Field(default_factory=dict)


# =====================================================
# 1. DOCUMENT
# =====================================================

class Document(CoreObject):

    type: str
    
    schema_id: UUID
    schema_version: int = 1
    
    version: int = 1
    
    status: DocumentStatus = DocumentStatus.DRAFT
    
    title: str = ""
    
    data: dict[str, Any] = Field(default_factory=dict)
    
    content: str = ""
    
    tags: list[str] = Field(default_factory=list)


# =====================================================
# 2. DOCUMENT SCHEMA
# =====================================================

class DocumentSchema(CoreObject):

    name: str
    
    document_type: str
    
    version: int = 1
    
    description: str = ""
    
    json_schema: dict[str, Any]
    
    status: str = "active"
    
    def schema_reference(self) -> str:
        return f"{self.document_type}.v{self.version}"


# =====================================================
# 3. RELATIONSHIP
# =====================================================

class Relationship(CoreObject):

    source_id: UUID
    
    target_id: UUID
    
    type: str
    
    inverse_type: str | None = None
    
    properties: dict[str, Any] = Field(
        default_factory=dict
    )


# =====================================================
# 4. COLLECTION
# =====================================================

class Collection(CoreObject):

    name: str
    
    description: str = ""
    
    collection_type: str = "static"
    
    # Static collections contain explicit document IDs.
    document_ids: list[UUID] = Field(
        default_factory=list
    )
    
    # Dynamic collections use query expressions.
    query: dict[str, Any] = Field(
        default_factory=dict
    )
    
    sort: dict[str, Any] = Field(
        default_factory=dict
    )


# =====================================================
# 5. EVENT
# =====================================================

class Event(CoreObject):

    type: str
    
    aggregate_type: str
    aggregate_id: UUID
    
    aggregate_version: int
    
    payload: dict[str, Any] = Field(
        default_factory=dict
    )
    
    status: EventStatus = EventStatus.PENDING
    
    occurred_at: datetime = Field(default_factory=utcnow)
    
    published_at: datetime | None = None
    
    correlation_id: UUID | None = None
    causation_id: UUID | None = None
    
    idempotency_key: str | None = None


# =====================================================
# 6. ACTION
# =====================================================

class Action(CoreObject):

    name: str
    
    description: str = ""
    
    handler: str
    
    input_schema: dict[str, Any] = Field(
        default_factory=dict
    )
    
    output_schema: dict[str, Any] = Field(
        default_factory=dict
    )
    
    timeout_seconds: int = 300
    
    max_retries: int = 3
    
    status: ActionStatus = ActionStatus.ACTIVE


# =====================================================
# 7. WORKFLOW
# =====================================================

class WorkflowStep(BaseModel):

    model_config = ConfigDict(extra="forbid")
    
    id: str
    
    action_id: UUID
    
    parameters: dict[str, Any] = Field(
        default_factory=dict
    )
    
    async_execution: bool = True
    
    continue_on_error: bool = False


class Workflow(CoreObject):

    name: str
    
    description: str = ""
    
    version: int = 1
    
    status: WorkflowStatus = WorkflowStatus.DRAFT
    
    trigger_event: str
    
    steps: list[WorkflowStep] = Field(
        default_factory=list
    )


# =====================================================
# 8. USER
# =====================================================

class User(CoreObject):

    name: str
    
    email: EmailStr
    
    roles: list[str] = Field(
        default_factory=list
    )
    
    status: UserStatus = UserStatus.ACTIVE


# =====================================================
# 9. DOCUMENT REVISION
# =====================================================

class DocumentRevision(CoreObject):

    document_id: UUID
    
    version: int
    
    snapshot: dict[str, Any]
    
    change_summary: str = ""


# =====================================================
# 10. WORKFLOW EXECUTION
# =====================================================

class WorkflowExecution(CoreObject):

    workflow_id: UUID
    
    workflow_version: int
    
    trigger_event_id: UUID | None = None
    
    status: ExecutionStatus = ExecutionStatus.PENDING
    
    context: dict[str, Any] = Field(
        default_factory=dict
    )
    
    started_at: datetime | None = None
    
    completed_at: datetime | None = None
    
    error: str | None = None


# =====================================================
# 11. WORKFLOW TASK
# =====================================================

class WorkflowTask(CoreObject):

    execution_id: UUID
    
    step_id: str
    
    action_id: UUID
    
    status: TaskStatus = TaskStatus.PENDING
    
    input: dict[str, Any] = Field(
        default_factory=dict
    )
    
    output: dict[str, Any] = Field(
        default_factory=dict
    )
    
    attempts: int = 0
    
    started_at: datetime | None = None
    
    completed_at: datetime | None = None
    
    error: str | None = None
