# Acceptance criteria

What must be true before a function is accepted. The test cases are in [test cases](../10-testing/TEST_CASES.md). "Live" criteria can only be met in production.

| Area | Criteria | Checked by |
| --- | --- | --- |
| Account (FR-001 to FR-004) | An account without a confirmed address cannot sign in. The link works for 24 hours. Asking again gives the same answer for every address | TC-001, TC-002 |
| Access (FR-005, FR-006) | A role reaches its own work and nothing else, on every API route **and every admin screen it needs**. Two-step login cannot be skipped. Changes are in the audit log | TC-003, TC-006, TC-007. The admin screen part fails today ([PROD-080](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-080)) |
| Catalogue (FR-007 to FR-010) | Filters combine on one variant. An import never empties fields that are not in the file | TC-008 to TC-011 |
| Cart and stock (FR-011, FR-012) | Of 50 buyers for the last piece, one gets it | TC-012, TC-013 |
| Checkout (FR-013 to FR-017) | The total equals subtotal − discount + GST + delivery. GST is split by state. Without a GSTIN there is none. A changed price needs a new yes. Ordering twice gives one order | TC-016 to TC-018 |
| Payment (FR-018 to FR-021) | A repeated, late or lost message pays an order once. A false signature is refused | TC-021 to TC-024. **Live:** TC-101 |
| Invoice (FR-024, FR-025) | Numbers have no gaps with 100 invoices at once. A document cannot be changed. A refund has a credit note or appears in the list | TC-026, TC-023. Open: accountant's review |
| Delivery (FR-027 to FR-029) | A lost courier answer never books twice. No invented tracking number | TC-028, TC-029. **Live:** TC-103 |
| Returns (FR-030 to FR-032) | Only delivered orders within the period. Refunds never pass the amount paid | TC-030, TC-031. **Live:** TC-102 |
| Custom print (FR-033 to FR-037) | A file above the limit, with a false type or with a virus is refused. Quote, payment and print job belong together | TC-032, TC-033, TC-035. **Live:** TC-104 |
| Personalised (FR-038) | Nothing is printed before approval | TC-034 |
| Workshop (FR-039 to FR-041) | A job goes only to a fitting printer. A failed check prints again | TC-036, TC-037 |
| Companies (FR-042 to FR-045) | Members see only their company. Typed prices need staff | TC-038, TC-039 |
| Support (FR-046 to FR-049) | Files are checked and private. Replies by email find their ticket | TC-040, TC-041 |
| Content (FR-050, FR-051) | Drafts are never public | TC-043, TC-044 |
| Email (FR-052) | Each email is sent once, also after an outage | TC-042. **Live:** real inbox |
| Stock control (FR-053 to FR-056) | Every change writes one ledger line | TC-013 to TC-015 |

The whole platform is accepted as described in the [BRD](../01-business/BRD.md#acceptance).
