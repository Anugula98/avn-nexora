# Component architecture

The parts inside the API and the shop. Every module has its own page in the [module catalogue](../04-modules/MODULE_CATALOG.md), and the [dependency list](../04-modules/MODULE_DEPENDENCIES.md) is generated from the code.

## Modules of the API

```mermaid
flowchart TB
    subgraph Shop
        catalog --> media_master
        cart --> inventory
        wishlist
        checkout --> orders
        promotions
    end
    subgraph Money
        payments --> invoices
        tax
        accounting
    end
    subgraph Making
        printing --> quotations
        pricing
        quotations --> manufacturing
    end
    subgraph After the sale
        shipping
        returns
        support
    end
    subgraph Base
        accounts
        audit
        common
        events
        integrations
        notifications
    end
    b2b --> orders
    orders --> payments
    returns --> payments
    shipping --> integrations
    payments --> integrations
```

## Inside a module

```mermaid
flowchart LR
    V[views.py] --> S[services.py]
    A[admin.py] --> S
    T[tasks.py] --> S
    S --> M[models.py]
    S --> O[services of other modules]
    V --> Z[serializers.py]
```

| File | Holds |
| --- | --- |
| `models.py` | Tables and their rules |
| `services.py` | Business rules, transactions, locks |
| `views.py`, `serializers.py`, `urls.py` | API. No business rules |
| `admin.py` | Staff screens. Actions call services |
| `tasks.py` | Background jobs. Call services |
| `tests/` | Tests of the module |

Some modules split `services.py`, for example `inventory/wms_services.py`.

## Shared parts in `common`

| Part | File |
| --- | --- |
| Feature flags with cache | `common/flags.py` |
| Request limits and visitor address | `common/ratelimit.py` |
| Start-up checks | `common/checks.py` |
| Metrics for Prometheus | `common/metrics.py` |
| Guards against unsafe locks and transactions | `common/lockguard.py`, `common/transactionguard.py` |
| Check of soft links | `common/integrity.py` |
| Staff rights in Django admin | `common/admin_ops.py` |
| Failed background jobs | `common/tasks.py` |

## Parts of the shop

| Part | Where |
| --- | --- |
| Pages | `frontend/src/app/` |
| Building blocks | `frontend/src/components/ui/` |
| 3D | `frontend/src/components/three/`, `frontend/src/three/` |
| Calls to the API | `frontend/src/services/` |
| Visitor address for the API | `frontend/src/proxy.ts` |

See the [design system](../08-ui-ux/DESIGN_SYSTEM.md).
