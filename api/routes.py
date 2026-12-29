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
