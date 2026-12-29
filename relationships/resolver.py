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
