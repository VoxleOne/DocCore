Let's make DocCore something we can actually run and interact with.


OBJECTIVE: build the Query Engine, connect it to the Document Manager, and expose a useful browser interface.

Our next milestone will be:

DocCore v0.1 — First runnable application

we'll be able to:

    Open DocCore in a browser.
    Browse documents.
    Create customers, products and orders.
    Search the Vault.
    Navigate relationships.
    See backlinks.
    Inspect document history.

We'll use React eventually, but I'd initially expose a simple interface through FastAPI so we can test the actual runtime without waiting for frontend development.

1. First, fix our package structure

Let's settle on this structure:
text

DocCore/
│
├── core/
│   ├── objects.py
│   └── exceptions.py
│
├── storage/
│   └── database.py
│
├── documents/
│   ├── manager.py
│   └── serializer.py
│
├── schemas/
│   └── registry.py
│
├── relationships/
│   ├── resolver.py
│   └── indexer.py
│
├── queries/
│   └── engine.py
│
├── api/
│   └── routes.py
│
├── templates/
│   └── vault.html
│
├── examples/
│   └── seed.py
│
├── main.py
└── requirements.txt

2. The Query Engine

Create DocCore/queries/engine.py.

This engine should understand document types, structured data, status and relationships.

We'll start with PostgreSQL JSONB queries.
queries/engine.py
```python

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

```
This gives us a generic query mechanism without writing customer-specific or invoice-specific SQL.

A note: this initial search is substring matching, not a full-text search engine. We'll add PostgreSQL full-text indexing later.
Important correction to the relationship query

For the relationship portion, use this simpler SQLAlchemy expression instead of the intermediate relationship_query in the code above:

```python

incoming = select(
    RelationshipRecord.source_id
).where(
    RelationshipRecord.tenant_id == tenant_id,
    RelationshipRecord.target_id == target_id
)

outgoing = select(
    RelationshipRecord.target_id
).where(
    RelationshipRecord.tenant_id == tenant_id,
    RelationshipRecord.source_id == target_id
)

if relationship:
    incoming = incoming.where(
        RelationshipRecord.relationship_type == relationship
    )
    outgoing = outgoing.where(
        RelationshipRecord.relationship_type == relationship
    )

statement = statement.where(
    or_(
        DocumentRecord.id.in_(incoming),
        DocumentRecord.id.in_(outgoing)
    )
)

```
This retrieves documents connected to the requested document in either direction.

3. Expose the Query Engine through REST

Add this endpoint to api/routes.py:
```python
## ATTENTION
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
## END ATTENTION
```

The second request retrieves documents connected to that customer through the specified relationship.
4. Now let's give DocCore a browser interface

I don't want we to wait until we've built a sophisticated React frontend to see something working.

Let's create a very simple Vault explorer.

Create DocCore/templates/vault.html.

```
<!DOCTYPE html>
<html>
<head>
    <title>DocCore Vault</title>

    <style>
        body {
            margin: 0;
            font-family: Arial, sans-serif;
            background: #1e1e1e;
            color: #ddd;
        }
    
        header {
            padding: 18px;
            background: #292929;
            font-size: 22px;
            font-weight: bold;
        }
    
        .container {
            display: grid;
            grid-template-columns: 300px 1fr;
            height: calc(100vh - 60px);
        }
    
        aside {
            background: #252525;
            padding: 20px;
            overflow-y: auto;
        }
    
        main {
            padding: 30px;
            overflow-y: auto;
        }
    
        input, select, button {
            padding: 10px;
            margin: 5px 0;
            width: 100%;
            box-sizing: border-box;
        }
    
        button {
            background: #7357d9;
            color: white;
            border: none;
            cursor: pointer;
        }
    
        button:hover {
            background: #886ce8;
        }
    
        .document {
            padding: 12px;
            border-bottom: 1px solid #444;
            cursor: pointer;
        }
    
        .document:hover {
            background: #383838;
        }
    
        .muted {
            color: #999;
            font-size: 12px;
        }
    
        pre {
            white-space: pre-wrap;
            background: #292929;
            padding: 20px;
        }
    </style>
</head>

<body>

<header>DocCore</header>

<div class="container">

    <aside>
    
        <h3>Vault Explorer</h3>
    
        <input
            id="tenant"
            placeholder="Tenant UUID"
        >
    
        <input
            id="search"
            placeholder="Search documents"
        >
    
        <button onclick="loadDocuments()">
            Search
        </button>
    
        <div id="documentList"></div>
    
    </aside>
    
    <main>
    
        <h2 id="title">Welcome to DocCore</h2>
    
        <div id="details">
            Select a document to explore.
        </div>
    
    </main>

</div>

<script>

function headers() {
    return {
        "Content-Type": "application/json",
        "X-Tenant-ID": document.getElementById("tenant").value
    };
}

async function loadDocuments() {

    const search = document.getElementById("search").value;
    
    const response = await fetch("/api/v1/query", {
        method: "POST",
        headers: headers(),
        body: JSON.stringify({
            search: search,
            limit: 100
        })
    });
    
    if (!response.ok) {
        alert("Unable to retrieve documents");
        return;
    }
    
    const documents = await response.json();
    
    const list = document.getElementById("documentList");
    
    list.innerHTML = "";
    
    documents.forEach(doc => {
    
        const item = document.createElement("div");
    
        item.className = "document";
    
        const heading = document.createElement("strong");
        heading.textContent = doc.title || doc.business_key || doc.type;
    
        const metadata = document.createElement("div");
        metadata.className = "muted";
        metadata.textContent = doc.type + " · v" + doc.version;
    
        item.append(heading, metadata);
    
        item.onclick = () => openDocument(doc.id);
    
        list.appendChild(item);
    });
}

async function openDocument(id) {

    const response = await fetch(
        "/api/v1/documents/" + id,
        { headers: headers() }
    );
    
    if (!response.ok) {
        alert("Unable to open document");
        return;
    }
    
    const doc = await response.json();
    
    document.getElementById("title").textContent =
        doc.title || doc.type;
    
    const details = document.getElementById("details");
    
    details.innerHTML = "";
    
    const metadata = document.createElement("pre");
    metadata.textContent = JSON.stringify({
        id: doc.id,
        type: doc.type,
        business_key: doc.business_key,
        status: doc.status,
        version: doc.version,
        data: doc.data
    }, null, 2);
    
    const markdown = document.createElement("pre");
    markdown.textContent = doc.markdown;
    
    details.append(metadata, markdown);
}

</script>

</body>
</html>
```


This is deliberately a basic explorer, not yet a Markdown editor. It uses textContent rather than inserting document content as HTML, avoiding an unnecessary script-injection risk.

5. Add the Vault route

In main.py:
```python

from pathlib import Path
from fastapi.responses import HTMLResponse

@app.get("/vault", response_class=HTMLResponse)
def vault():

    template = (
        Path(__file__).parent
        / "templates"
        / "vault.html"
    )
    
    return HTMLResponse(template.read_text())
```

we can now access:

http://localhost:8000/vault

The interface will let we browse and inspect wer documents.
6. Dependencies

Our requirements.txt should now contain:

```text

fastapi
uvicorn[standard]
sqlalchemy>=2.0
psycopg[binary]
pydantic[email]>=2.0
jsonschema
pyyaml
```
Install:
```bash

pip install -r requirements.txt
```
For database initialization, use Alembic migrations as soon as we move beyond the initial prototype.
7. What I want to build next

We're approaching the point where DocCore becomes genuinely interesting.

I propose three developments:
A. Document editor

Not just a viewer.

A proper editor with:

    Markdown editing.
    YAML frontmatter editing.
    Automatic saving.
    Version history.
    Wikilink autocomplete.
    Document type awareness.

B. Dynamic forms

Imagine registering an invoice schema.

DocCore automatically generates an invoice entry form.

No custom frontend programming.
C. Document graph

A visual representation of relationships, similar to Obsidian's graph view.

Click a customer and see its orders, invoices, payments and shipments.
8. One practical recommendation

Before adding more functionality, let's run a small integration test against PostgreSQL.

There are still a few integration tasks between the earlier snippets: Alembic migrations, complete LinkIndexer integration, and automated tests for tenant isolation and concurrent updates. We should resolve these before calling the application runnable in a production sense.

I would rather have we running a small working DocCore than looking at an impressive collection of disconnected Python modules.

Our next milestone: DocCore should become a usable document application, not merely an API.

And I particularly want to get the dynamic form generator working. That's when we'll demonstrate that new business applications can emerge from document schemas rather than hand-coded screens.