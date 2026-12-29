from DocCore.queries.engine import QueryEngine


@router.post("/query")
def query_documents(
    request: dict,
    x_tenant_id: UUID = Header(...)
):
    with Session(engine) as session:

        query_engine = QueryEngine(session)
    
        try:
            return query_engine.query(
                tenant_id=x_tenant_id,
                document_type=request.get("type"),
                filters=request.get("filters"),
                search=request.get("search"),
                related_to=request.get("related_to"),
                relationship=request.get("relationship"),
                limit=request.get("limit", 50),
                offset=request.get("offset", 0),
                order_by=request.get("order_by", "created_at"),
                descending=request.get("descending", True)
            )
    
        except ValueError as exc:
            raise HTTPException(400, str(exc))

Example request:
json

{
  "type": "invoice",
  "filters": {
    "status": "issued",
    "data.payment_status": "outstanding"
  },
  "limit": 50,
  "order_by": "created_at"
}

Another example:
json

{
  "related_to": "CUST-0001",
  "relationship": "references"
}
#############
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

