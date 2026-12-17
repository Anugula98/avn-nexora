# Approval workflows

Where the system waits for a person to say yes. Everything else happens by itself.

| What | Who approves | How | If not approved | Same person allowed? |
| --- | --- | --- | --- | --- |
| Print quote: price | Quotation Manager sends it, customer accepts | `/admin/quotations`, `/quotes/[id]` | Expires after 168 hours by default | — |
| Personalised design | Customer | `/personalised` | Customer asks for a change; nothing is printed | — |
| Return request | Order Manager | Django admin action | Stays *requested* | — |
| Return inspection and refund | Finance | Django admin action | Order goes back to *delivered* | Yes, when one person has both roles |
| Stock adjustment | Inventory staff | Django admin action | Stays *pending*, stock unchanged | Yes |
| Stock transfer | Inventory staff, in two steps | *Dispatch*, *Receive* | Stays *draft* or on the way | Yes |
| Company account | Staff | API; in Django admin by editing the record | Rejected or suspended | — |
| Company purchase order | Approver of the company | API | Rejected | No limit check for the approver's own orders |
| Compatibility between products | Staff | Verify action | Shown as not verified | Yes |
| Tax record | Staff | Verify action | Not used by the tax service | Yes |
| Quality check of a print | Operator | `/admin/manufacturing` | New print job | Yes |
| Legal page | Staff publish it | Django admin | Stays hidden | Yes |

No approval needs two different staff members. For refunds and stock corrections the audit log shows who did it.

## Purchase order approval

```mermaid
flowchart TD
    A[Member creates a purchase order] --> B{Total within the member's limit?}
    B -- Yes --> C[Approved]
    B -- No --> D[Waiting for approval]
    D --> E{Approver}
    E -- Yes --> C
    E -- No --> F[Rejected]
    C --> G{Prices from a quote, or not below the agreed or catalogue price?}
    G -- Yes --> H[Company or staff convert it]
    G -- No --> I[Only staff convert it]
```
