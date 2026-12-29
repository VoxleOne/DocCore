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

from docucore.relationships.resolver import (
    RelationshipResolver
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
        resolver = RelationshipResolver(session),
        link_result = resolver.synchronize(document),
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
        resolver = RelationshipResolver(session),
        link_result = resolver.synchronize(document),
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
