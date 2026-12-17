# System architecture

AVN Nexora is one shop website, one Django API with the business logic, one background worker and one PostgreSQL database. This page shows the whole system; the other pages in this folder go deeper.

## System context

```mermaid
flowchart LR
    C[Customers and companies] --> S((AVN Nexora))
    T[Staff] --> S
    S --> R[Razorpay: payments]
    S --> D[Delhivery or Shiprocket: parcels]
    S --> L[Cloudinary: pictures and private files]
    S --> M[Mail provider]
    S --> E[Sentry: errors]
    P[Prometheus] --> S
    S -. accounting files .-> A[Accountant]
```

| Outside system | Why | State |
| --- | --- | --- |
| Razorpay | Payments and refunds | Implemented; only test mode used so far |
| Delhivery, Shiprocket | Rates, parcels, tracking, return pickups | Implemented; no booking sent by the app yet |
| Cloudinary | Pictures and private customer files | Implemented; no live account checked |
| Mail provider | Account and order emails | Implemented; staging writes mails to the log |
| Sentry | Error reports without personal data | Implemented; no project connected |
| Printers | — | No connection. Staff start prints by hand |

## Parts

```mermaid
flowchart TB
    B[Browser] -->|HTTPS| N[Next.js shop]
    B -->|3D files, staff admin| A
    N -->|/api/v1| A[Django API, gunicorn]
    A --> P[(PostgreSQL)]
    A --> R[(Redis: cache, limits, queue)]
    R --> W[Celery worker and scheduler]
    W --> P
    W --> V[ClamAV]
    A --> X[Outside systems]
    W --> X
```

| Part | Does | Technology |
| --- | --- | --- |
| Shop | Pages for customers, a few for staff | Next.js 16, React 19, TypeScript |
| API | Business rules, Django admin, Wagtail | Django 6.1, Django REST Framework, Wagtail 8 |
| Worker | Invoices, emails, tracking, file checks, daily comparisons | Celery 5.4 |
| Database | All business data | PostgreSQL |
| Redis | Cache, request limits, job queue | Redis 7 |
| Scanner | Checks uploads for viruses | ClamAV |

## Main flows

Payment, checkout, shipping, returns and file uploads have their own diagrams in the [end-to-end processes](../05-processes/END_TO_END_PROCESSES.md). Where data goes:

```mermaid
flowchart LR
    subgraph Customer
        C1[Address and email]
        C2[3D file]
        C3[Card data]
    end
    C1 --> O[Orders]
    O --> K[Courier]
    O --> I[Invoice]
    O --> M[Mail provider]
    C2 --> F[Private storage]
    F --> Q[Quote and print job]
    C3 --> Z[Razorpay only]
    Z -->|payment ID, status| O
```

Card data never reaches this system.

## More

- [Solution architecture](SOLUTION_ARCHITECTURE.md): which part solves which need
- [Technical architecture](TECHNICAL_ARCHITECTURE.md): rules for code, transactions, stock and events
- [Components](COMPONENT_ARCHITECTURE.md), [integrations](INTEGRATION_ARCHITECTURE.md), [security](SECURITY_ARCHITECTURE.md), [deployment](DEPLOYMENT_ARCHITECTURE.md)
- [Decisions](ARCHITECTURE_DECISIONS.md) and [technical requirements](TRD.md)
