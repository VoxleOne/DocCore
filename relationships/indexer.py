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
