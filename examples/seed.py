from uuid import uuid4

from docucore.documents.manager import DocumentManager

tenant_id = uuid4()

manager = DocumentManager()

customer_schema = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "tax_id": {"type": "string"},
        "email": {"type": "string"},
        "credit_limit": {"type": "number"},
        "status": {
            "type": "string",
            "enum": ["active", "suspended", "inactive"]
        }
    },
    "required": ["name"],
    "additionalProperties": False
}

schema_id = manager.register_schema(
    tenant_id=tenant_id,
    document_type="customer",
    version=1,
    definition=customer_schema
)

customer = manager.create(
    tenant_id=tenant_id,
    document_type="customer",
    business_key="CUST-0001",
    title="ACME Corporation",
    data={
        "name": "ACME Corporation",
        "tax_id": "123456789",
        "email": "contact@acme.com",
        "credit_limit": 50000,
        "status": "active"
    },
    content="# ACME Corporation\n\nImportant customer."
)

print(customer)
print("Tenant ID:", tenant_id)
