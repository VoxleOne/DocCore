Everything is a document. Documents are the application.

Rather than building an ERP with a document-management layer, we build a document-native application platform.

Markdown becomes the fundamental building block. The platform interprets documents, understands their relationships and executes workflows associated with them.

This is a substantially different way of designing business software.
1. The central concept

Imagine that the entire application consists of documents.

For example:
text

/company
    /customers
        acme.md
        globex.md

    /products
        product-a.md
        product-b.md

    /sales
        SO-1001.md
        SO-1002.md

    /invoices
        INV-1001.md

    /workflows
        sales-order.md
        invoice-generation.md

    /schemas
        customer.md
        product.md
        sales-order.md

There is no traditional application-specific screen that needs to be developed for every entity.

The platform interprets the documents and generates the appropriate interface.

A customer document becomes a customer screen.

An invoice document becomes an invoice screen.

A workflow document becomes an executable workflow definition.

A schema document defines the structure of other documents.
2. Documents can define their own structure

Consider this schema:
yaml

---
type: schema
name: customer
version: 1
fields:
  - name: customer_id
    type: string
    required: true

  - name: name
    type: string
    required: true

  - name: tax_id
    type: string

  - name: email
    type: email

  - name: credit_limit
    type: decimal

  - name: status
    type: enum
    values:
      - active
      - suspended
      - inactive
---

The platform reads this document and knows how to:

    Validate customer records.
    Generate data-entry forms.
    Display customer information.
    Search customers.
    Create relationships.
    Expose customer data through APIs.

No customer-specific programming is necessary.

This is effectively a metadata-driven application framework.
3. Documents can define relationships

For example:
yaml

---
type: sales_order
id: SO-10025
customer: "[[ACME]]"
status: approved

items:
  - product: "[[Product A]]"
    quantity: 10
    unit_price: 500

  - product: "[[Product B]]"
    quantity: 5
    unit_price: 1500

total: 12500
---

The platform understands that:

    This is a sales order.
    It belongs to a customer.
    It contains products.
    It has a status.
    It has a monetary value.

It can automatically generate relationships and navigation.

We essentially have a graph database model expressed through documents.
4. Documents can define workflows

Now comes the really interesting part.

Consider a workflow definition:
yaml

---
type: workflow
name: sales_order_approval
trigger: sales_order.approved

steps:

  - action: reserve_inventory
    async: true

  - action: generate_invoice
    async: true

  - action: prepare_shipment
    async: true

  - action: notify_customer
    async: true
---

The workflow engine interprets the document.

When an order is approved, it initiates the corresponding operations.

Each operation can generate new documents and events.

Importantly, the workflow definition itself is versioned. Existing executions should remain associated with the version under which they started.
5. The architecture I would propose

I'd introduce a central component called the Document Runtime.
text

                 WEB CLIENT
                     |
                     v
              DOCUMENT RUNTIME
                     |
          +----------+----------+
          |          |          |
          v          v          v
       SCHEMA     DOCUMENT   RELATIONSHIP
       ENGINE      ENGINE      ENGINE
          |          |          |
          +----------+----------+
                     |
                     v
               EVENT ENGINE
                     |
                     v
              WORKFLOW ENGINE
                     |
          +----------+----------+
          |          |          |
          v          v          v
       WORKER     WORKER     WORKER
          |          |          |
          +----------+----------+
                     |
                     v
             PERSISTENCE LAYER

The Document Runtime would be responsible for understanding the entire application.

It would know:

    What document types exist.
    What fields they contain.
    How documents relate.
    What operations are available.
    Which workflows are associated with events.
    What permissions apply.

This is the heart of the platform.
6. One particularly important idea: documents should be self-describing

Imagine opening a document without knowing anything about the application.

The document should tell the platform:

    What am I?
    What data do I contain?
    What other documents do I reference?
    What is my current state?
    What operations can be performed on me?

This makes documents portable and allows generic software components to interpret them.

It also opens the door to AI agents interacting with the platform without requiring application-specific integrations for every document type.
7. What I would build first

I'd resist the temptation to implement the entire ERP.

Instead, I'd build a small proof of concept with five capabilities:

    Document creation and editing.
    Schema-driven document types.
    Automatic relationship resolution using wikilinks.
    Event generation when documents change.
    Asynchronous workflows that create and update documents.

For the first demonstration:

Create a customer → Create a sales order → Approve the order → Automatically generate an invoice.

Everything should happen through documents.

No hardcoded customer screen. No hardcoded order screen. No hardcoded invoice screen.

The platform generates the interface based on document definitions.
8. A name for this architectural concept

I'd provisionally call it:

Document-Native Application Platform (DNAP).

The underlying philosophy:

    Applications are not collections of screens connected to databases. They are collections of interconnected documents governed by schemas, relationships, events and workflows.

That's the architectural thesis worth exploring.
Where I'd like to take our next discussion

There is one technical question we should settle before designing the database or writing code:

Should every document be a physical Markdown file in a Vault, or should the platform store documents in a database and expose them as a virtual Markdown filesystem?

My initial preference is a hybrid:

    Markdown is the canonical representation.
    PostgreSQL provides transactional consistency and indexing.
    Object storage handles attachments.
    The Vault is exposed as a virtual filesystem.

This preserves the Obsidian philosophy without inheriting all the limitations of treating a filesystem as a transactional database.

I think this is the decision that will shape the entire project.
