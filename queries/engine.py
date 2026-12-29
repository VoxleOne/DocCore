from typing import Any
from uuid import UUID

from sqlalchemy import (
    select,
    or_,
    and_,
    cast,
    Text
)
from sqlalchemy.orm import Session

from DocCore.storage.database import (
    DocumentRecord,
    RelationshipRecord
)


class QueryEngine:

    def __init__(self, session: Session):
        self.session = session
    
    def query(
        self,
        tenant_id: UUID,
        document_type: str | None = None,
        filters: dict[str, Any] | None = None,
        search: str | None = None,
        related_to: str | UUID | None = None,
        relationship: str | None = None,
        limit: int = 50,
        offset: int = 0,
        order_by: str = "created_at",
        descending: bool = True,
    ):
    
        limit = max(1, min(limit, 200))
        offset = max(0, offset)
    
        statement = select(DocumentRecord).where(
            DocumentRecord.tenant_id == tenant_id,
            DocumentRecord.status != "deleted"
        )
    
        # Document type
        if document_type:
            statement = statement.where(
                DocumentRecord.document_type == document_type
            )
    
        # Structured filters
        for field, value in (filters or {}).items():
    
            if field == "status":
                statement = statement.where(
                    DocumentRecord.status == value
                )
    
            elif field == "title":
                statement = statement.where(
                    DocumentRecord.title == value
                )
    
            elif field == "business_key":
                statement = statement.where(
                    DocumentRecord.business_key == value
                )
    
            elif field.startswith("data."):
                key = field[5:]
    
                statement = statement.where(
                    DocumentRecord.data[key].astext == str(value)
                )
    
            else:
                raise ValueError(
                    f"Unsupported filter field: {field}"
                )
    
        # Full-text-like search (initial implementation)
        if search:
            pattern = f"%{search}%"
    
            statement = statement.where(
                or_(
                    DocumentRecord.title.ilike(pattern),
                    DocumentRecord.markdown.ilike(pattern),
                    DocumentRecord.business_key.ilike(pattern)
                )
            )
    
        # Relationship traversal
        if related_to is not None:
    
            if isinstance(related_to, UUID):
                target_id = related_to
            else:
                target = self.session.scalar(
                    select(DocumentRecord).where(
                        DocumentRecord.tenant_id == tenant_id,
                        DocumentRecord.business_key == related_to,
                        DocumentRecord.status != "deleted"
                    )
                )
    
                if target is None:
                    return []
    
                target_id = target.id
    
            relationship_conditions = [
                and_(
                    RelationshipRecord.source_id == target_id,
                    RelationshipRecord.target_id == DocumentRecord.id
                ),
                and_(
                    RelationshipRecord.target_id == target_id,
                    RelationshipRecord.source_id == DocumentRecord.id
                )
            ]
    
            relationship_query = select(
                RelationshipRecord.id
            ).where(
                RelationshipRecord.tenant_id == tenant_id,
                or_(*relationship_conditions)
            )
    
            if relationship:
                relationship_query = relationship_query.where(
                    RelationshipRecord.relationship_type == relationship
                )
    
            statement = statement.where(
                DocumentRecord.id.in_(
                    select(RelationshipRecord.source_id).where(
                        RelationshipRecord.tenant_id == tenant_id,
                        RelationshipRecord.target_id == target_id,
                        *(
                            [RelationshipRecord.relationship_type == relationship]
                            if relationship else []
                        )
                    )
                )
                |
                DocumentRecord.id.in_(
                    select(RelationshipRecord.target_id).where(
                        RelationshipRecord.tenant_id == tenant_id,
                        RelationshipRecord.source_id == target_id,
                        *(
                            [RelationshipRecord.relationship_type == relationship]
                            if relationship else []
                        )
                    )
                )
            )
    
        # Safe sorting
        allowed_sort_fields = {
            "created_at": DocumentRecord.created_at,
            "updated_at": DocumentRecord.updated_at,
            "title": DocumentRecord.title,
            "business_key": DocumentRecord.business_key,
            "document_type": DocumentRecord.document_type
        }
    
        sort_column = allowed_sort_fields.get(order_by)
    
        if sort_column is None:
            raise ValueError("Unsupported sort field")
    
        statement = statement.order_by(
            sort_column.desc() if descending
            else sort_column.asc()
        )
    
        statement = statement.limit(limit).offset(offset)
    
        documents = self.session.scalars(statement).all()
    
        return [
            {
                "id": str(doc.id),
                "type": doc.document_type,
                "business_key": doc.business_key,
                "title": doc.title,
                "status": doc.status,
                "version": doc.version,
                "data": doc.data,
                "created_at": doc.created_at.isoformat()
            }
            for doc in documents
        ]
