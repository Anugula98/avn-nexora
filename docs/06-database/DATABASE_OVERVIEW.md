# Database overview

PostgreSQL holds all business data. CI tests on version 16, local runs on 17.4, and staging runs on Neon. The schema comes only from Django models and migrations.

| | |
| --- | --- |
| Own tables | 152 models in 26 modules |
| Other tables | Django, Wagtail, taggit and the task system |
| Named rules | 159 constraints, plus two triggers for money |
| Cache and queue | Redis. It holds nothing that cannot be rebuilt |
| Files | Cloudinary or disk. The database holds only their address |

## Documents

| Question | Document |
| --- | --- |
| Which tables exist? | [Schema](DATABASE_SCHEMA.md) |
| What does a table hold, column by column? | [Pages per module](DATABASE_SCHEMA.md) |
| What does a column name mean? | [Data dictionary](DATA_DICTIONARY.md) |
| How are tables linked? | [Relationships](TABLE_RELATIONSHIPS.md), [diagrams](ENTITY_RELATIONSHIP_DIAGRAM.md) |
| Which rules and indexes are there? | [Indexes and constraints](INDEXES_AND_CONSTRAINTS.md) |
| How long is data kept? | [Data lifecycle](DATA_LIFECYCLE.md) |
| How does the schema change? | [Migrations](DATABASE_MIGRATIONS.md) |
| Where does starting data come from? | [Seeding](DATA_SEEDING.md) |

The schema, dictionary, relationship, index and module pages are generated from the models. CI fails when they are out of date.

## Design rules

- **Owner:** each table belongs to one module. Other modules use its services.
- **Money** is `numeric` with two decimals, in INR. Never a floating-point number.
- **Orders, invoices and quotes copy** names, prices and tax, so later changes in the catalogue do not alter them.
- **The database protects money itself:** check constraints for totals, and the triggers `refund_total_lte_paid` and `creditnote_total_lte_invoice`.
- **Locks:** services lock the order, stock or coupon row before they change it. `common/lockguard.py` refuses a lock pattern that fails on PostgreSQL.
- **Transactions:** there is no transaction per request. Each service opens its own ([technical architecture](../03-architecture/TECHNICAL_ARCHITECTURE.md#transactions)).
- **Soft links:** some rows hold the number of another record without a foreign key, for history. A daily job reports numbers that point to nothing. They are listed under [relationships](TABLE_RELATIONSHIPS.md).

## Main entities

```mermaid
erDiagram
    USER ||--o{ ORDER : places
    USER ||--o{ ADDRESS : saves
    PRODUCT ||--|{ VARIANT : has
    VARIANT ||--o{ INVENTORY_LEVEL : "is stocked as"
    VARIANT ||--o{ INVENTORY_MOVEMENT : "moves in"
    CART ||--o{ CART_ITEM : contains
    VARIANT ||--o{ CART_ITEM : "is in"
    ORDER ||--|{ ORDER_LINE : contains
    ORDER ||--o{ PAYMENT : "is paid by"
    PAYMENT ||--o{ REFUND : "is returned by"
    ORDER ||--o| INVOICE : "is billed by"
    INVOICE ||--o{ CREDIT_NOTE : "is reduced by"
    ORDER ||--o| SHIPMENT : "is sent as"
    ORDER ||--o{ RETURN_REQUEST : "comes back as"
    MODEL_FILE ||--o{ QUOTE_REQUEST : "is priced in"
    QUOTE_REQUEST |o--o| ORDER : becomes
    ORDER ||--o{ PRINT_JOB : "is made by"
    PRINT_JOB }o--o| PRINTER : "runs on"
```

Some of these links are numbers without a foreign key. The exact form is in [relationships](TABLE_RELATIONSHIPS.md).
