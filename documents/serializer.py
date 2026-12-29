import yaml


def serialize_document(
    document_id,
    document_type,
    schema_id,
    schema_version,
    version,
    status,
    title,
    data,
    content
):
    frontmatter = {
        "id": str(document_id),
        "type": document_type,
        "schema": str(schema_id),
        "schema_version": schema_version,
        "version": version,
        "status": status,
        "title": title,
        "data": data,
    }

    header = yaml.safe_dump(
        frontmatter,
        sort_keys=False,
        allow_unicode=True
    )
    
    return f"---\n{header}---\n\n{content}"
