I think this deserves serious exploration. In fact, I'd suggest we approach it as a software architecture and product-design exercise rather than simply trying to extend Obsidian.

There is a potentially interesting idea here:
A document-centric, event-driven ERP platform

The central proposition:

Every business process produces documents. Documents are interconnected. Events trigger processes. Humans interact with the system through documents.

Obsidian provides an interesting model for the human-facing part of this architecture.

But we need to distinguish three things:

    The business engine that executes transactions.
    The document engine that creates and maintains business documents.
    The knowledge interface that allows humans to navigate, understand and manage everything.

Let's explore how these fit together.
1. The fundamental architecture

I'd start with five layers.
Layer	Responsibility
User interface	Obsidian-like browser experience
Document layer	Markdown documents and attachments
Business layer	Orders, invoices, inventory, accounting
Event layer	Asynchronous messaging and workflows
Persistence layer	Database, object storage and audit history

The architecture might look like this:
text

             USERS
               |
               v
       WEB APPLICATION
       (Obsidian-like UI)
               |
               v
        DOCUMENT ENGINE
         Markdown Vault
               |
        +------+------+
        |             |
        v             v
   BUSINESS API    DOCUMENT API
        |             |
        v             v
   TRANSACTION     DOCUMENT
     ENGINE        GENERATOR
        |             |
        +------+------+
               |
               v
          EVENT BUS
               |
       +-------+-------+
       |       |       |
       v       v       v
    INVOICE  INVENTORY LOGISTICS
    WORKER   WORKER   WORKER
       |       |       |
       +-------+-------+
               |
               v
       DATABASE / STORAGE

The important principle is that the user interface doesn't need to know how the business processes execute.

It displays the current state and allows users to initiate actions.

The backend handles the actual work.
2. The most important design decision: documents versus transactions

This is where I'd be particularly careful.

Suppose we have a sales order.

The order has:

    Customer.
    Products.
    Quantities.
    Prices.
    Taxes.
    Payment terms.
    Delivery information.

We could represent it as Markdown:
yaml

---
id: SO-10025
type: sales_order
customer: "[[ACME Corporation]]"
status: approved
currency: BRL
total: 12500.00
created: 2026-12-27
---

And its body:
markdown

# Sales Order SO-10025

## Items

| Product | Quantity | Unit Price |
|---|---:|---:|
| Product A | 10 | 500.00 |
| Product B | 5 | 1500.00 |

## Workflow

- [x] Order received
- [x] Order approved
- [ ] Invoice generated
- [ ] Shipment prepared

## Related Documents

- [[Customer ACME]]
- [[Invoice INV-10025]]
- [[Manifest MAN-10025]]

This is excellent for human interaction.

However, I'd make one important architectural distinction:

The Markdown document should not necessarily be the authoritative transactional record.

For example, two users could modify the same order simultaneously. An invoice could be generated twice. An inventory update could fail halfway through.

I'd therefore use:

    PostgreSQL as the authoritative transactional database.
    Markdown as the human-readable document representation.
    Object storage for PDFs, attachments and other binary documents.
    An event bus for asynchronous processing.

The document and transaction layers remain synchronized through controlled APIs and events.

This gives us the advantages of both worlds.
3. Documents become participants in workflows

This is probably the most exciting aspect.

Consider a purchase order.

Its lifecycle might be:
text

PURCHASE ORDER CREATED
          |
          v
PURCHASE ORDER APPROVED
          |
          v
      EVENT PUBLISHED
          |
          v
    SUPPLIER NOTIFIED
          |
          v
    GOODS RECEIVED
          |
          v
    RECEIPT GENERATED
          |
          v
    INVENTORY UPDATED
          |
          v
    ACCOUNTS PAYABLE
          |
          v
    PAYMENT SCHEDULED

Each step can be handled independently.

The system doesn't need a user sitting in front of the application.

Each worker:

    Receives an event.
    Retrieves the relevant business data.
    Performs its operation.
    Generates or updates documents.
    Publishes another event.

This is a classic event-driven architecture.

There is an important additional feature I'd introduce: every event should be traceable back to the documents and transactions that caused it.

That gives us a complete business history.
4. The graph becomes a business intelligence interface

Here's where Obsidian's linking model becomes particularly valuable.

Imagine opening a customer record:
text

ACME CORPORATION

CUSTOMER INFORMATION

Orders
  - SO-10025
  - SO-10026
  - SO-10031

Invoices
  - INV-10025
  - INV-10026

Payments
  - PAY-10018
  - PAY-10022

Shipments
  - MAN-10025
  - MAN-10026

Every document is connected to the others.

You can navigate:

    From customer to order.
    From order to invoice.
    From invoice to payment.
    From order to shipment.
    From shipment to delivery confirmation.

The graph isn't just a visualization. It represents the relationships within the business.

And because the documents are Markdown, humans can inspect them without needing specialized reporting tools.
5. An interesting additional possibility: documents as executable workflows

I'd go one step further.

Imagine a document containing:
yaml

---
type: sales_order
id: SO-10025
status: approved

actions:
  - generate_invoice
  - reserve_inventory
  - prepare_shipment
---

When the order becomes approved, the system schedules the three actions.

Each action is processed asynchronously.

The document becomes a representation of both the business object and its available operations.

I'd implement these operations through a controlled workflow engine, rather than allowing arbitrary code embedded in Markdown.

This could eventually give us something quite powerful:

    Documents define business context.
    Events trigger business actions.
    Workers execute business actions.
    Results update documents.
    Users monitor everything through the document interface.

6. What technology would I use?

I would resist building everything from scratch.

A possible technology stack:
Function	Technology
Web interface	Obsidian-inspired interface
Markdown processing	Markdown parsers
Backend	Python / FastAPI
Transaction database	PostgreSQL
Event messaging	NATS
Workflow orchestration	Temporal
File storage	MinIO / S3
Search	PostgreSQL initially
Authentication	Keycloak
Deployment	Docker

Some interesting projects to investigate:

    Temporal — particularly useful for long-running asynchronous business processes.
    NATS — lightweight event-driven communication.
    SilverBullet — worth investigating as a possible alternative interface.
    PostgreSQL — transactional persistence.

My preference would be to start with PostgreSQL, NATS and Temporal. Each solves a different problem.
7. What would an MVP look like?

I wouldn't start by building an ERP.

I'd build a small but functional business document platform.
Phase 1: The document engine

Implement:

    Create documents.
    Edit documents.
    Store Markdown.
    Link documents.
    Maintain document versions.
    Search documents.
    Display backlinks.
    Provide a browser interface.

At this point, we have something resembling cloud-hosted Obsidian.
Phase 2: The asynchronous engine

Introduce:

    Event bus.
    Background workers.
    Job monitoring.
    Retry mechanisms.
    Workflow history.

Build a simple document-generation process.

For example:

ORDER_APPROVED → INVOICE_GENERATED

The invoice is automatically created and linked to the original order.
Phase 3: Business functionality

Introduce:

    Customers.
    Products.
    Sales orders.
    Purchase orders.
    Invoices.
    Inventory.
    Shipping manifests.

Now we have the foundations of a document-centric ERP.
Phase 4: AI

This is where things become particularly interesting.

An AI assistant could:

    Find relationships between documents.
    Summarize customer activity.
    Identify incomplete workflows.
    Draft purchase orders.
    Explain discrepancies.
    Generate management reports.
    Assist users in executing business operations.

Importantly, AI would propose or initiate controlled operations, while the transactional engine validates and executes them.
8. The three architectural principles I'd defend

There are three things I wouldn't compromise on:

1. Documents should be portable.

Markdown should remain readable outside the platform. Users should never be held hostage by a proprietary document format.

2. Business transactions must be reliable.

An invoice cannot be accidentally generated twice because a worker received the same event twice. We need idempotency, transactional consistency and audit trails.

3. The interface must be independent of the processing engine.

The same backend should be accessible through:

    Browser interface.
    Mobile application.
    API.
    AI agents.
    External business applications.

This is what makes it a platform rather than just another application.
9. The question I'd like to investigate with you

I see three possible directions, and they have quite different implications.

A. Cloud Obsidian

Essentially Obsidian hosted in the cloud, with asynchronous processing added.

B. Document-centric ERP

An ERP in which Markdown documents, links and asynchronous workflows are the primary user interaction model.

C. General-purpose document automation platform

A platform where users create document types, define relationships, configure workflows and automate processes. Commerce is simply one application.

My instinct is that C has the most interesting long-term potential, while B is probably the best initial application to validate the architecture.

But I'd like to explore one fundamental question before choosing:

Do you see Markdown as merely the storage format for business documents, or do you envision Markdown documents becoming the actual building blocks of the entire application — including defining data structures, relationships, business rules and workflows?

That distinction could determine practically the entire architecture.