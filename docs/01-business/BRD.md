# Business requirements document

What the business needs from AVN Nexora, and how we know it is met. The system behaviour that follows from it is in the [functional requirements](../02-product/FUNCTIONAL_REQUIREMENTS.md).

## Summary

AVN Nexora sells 3D printers, filament, resin, scanners, accessories and spare parts in India, prints parts from customers' files, and makes personalised products. One platform takes the order, the payment and the delivery, runs the workshop, and gives staff and accountant the records they need.

The software is built and tested with stand-ins for outside services. It is **not live**: production does not exist yet. The reasons are in the [launch blockers](../PRODUCTION_LAUNCH_BLOCKERS.md).

## Background and problem

A seller of 3D-printing goods usually needs a shop, a quoting tool, a workshop list, a stock sheet and an invoice program. Each holds its own copy of the order. That leads to overselling, quotes that get lost, refunds without a credit note, and figures the accountant cannot match. AVN Nexora keeps all of this in one system with one order record.

## Objectives

See [business objectives](BUSINESS_OBJECTIVES.md).

## Scope

**In scope**

- Online shop for products, with guest checkout
- Custom printing from STL, OBJ, 3MF and STEP files, with quotes
- Personalised products with design approval
- Payments and refunds through Razorpay, in INR
- Delivery in India through Delhivery, with Shiprocket as the alternative
- Invoices, credit notes and an accounting export
- Stock, warehouses, suppliers and workshop
- Company accounts, support tickets, services and website content

**Out of scope**

- Several sellers on one platform, a marketplace for digital files, turning pictures into 3D models, and automatic quotes from a slicer. Feature flags exist for these four; there is no working feature behind them
- Shops outside India and other currencies
- Cash register, offline sales, and selling through other marketplaces
- SMS, until the owner decides ([PROD-018](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-018))
- A network connection to printers
- E-invoicing and e-way bills

## Stakeholders and roles

See the [stakeholder analysis](STAKEHOLDER_ANALYSIS.md). What each staff role may do is in the [access control matrix](../09-security/ACCESS_CONTROL_MATRIX.md).

## Business requirements

"Met" means the code does it and automated tests ran. It does not mean proven with a live provider.

| ID | Requirement | Status |
| --- | --- | --- |
| BR-001 | Customers can find, compare and buy products online, with or without an account | Met |
| BR-002 | Prices and taxes are right for a seller in India, registered for GST or not | Met in code; no accountant has reviewed it |
| BR-003 | Money is taken and returned exactly once, and every difference is noticed | Met with stand-ins and Razorpay test mode; no live payment |
| BR-004 | The shop never sells stock it does not have | Partly: company purchase orders take no stock |
| BR-005 | Parcels are sent across India and customers can follow them | Met with stand-ins; no live parcel |
| BR-006 | Every paid order has a correct invoice, and every refund a credit note | Partly: the number is longer than GST allows |
| BR-007 | Customers can have their own 3D files printed at an agreed price | Met; the virus scanner was never run for real |
| BR-008 | Customers can order personalised products and approve the design first | Partly: no price or payment, and no staff screen for previews |
| BR-009 | The workshop knows what to print, on which printer, and checks quality | Met |
| BR-010 | Companies can buy with agreed prices, quotes and purchase orders | Partly: most steps have no screens |
| BR-011 | Customers can return goods, get a refund and use a warranty | Met |
| BR-012 | Customers get help and services within a promised time | Partly: agents have no reply screen, and missed deadlines are not checked automatically |
| BR-013 | Staff can change website content without a developer | Met |
| BR-014 | Each staff member can do their own work and nothing else, and it is recorded | Partly: most role accounts cannot open their admin screens |
| BR-015 | Customer data and files are protected and kept no longer than needed | Partly: no legal review and no self-service deletion |
| BR-016 | The accountant gets complete figures for each period | Met in code; formats not reviewed |
| BR-017 | Staff control warehouses, suppliers and buying | Partly: no screen receives goods |
| BR-018 | The shop keeps running, and can be restored after a failure | Partly: proven on a local computer only |
| BR-019 | Customers are told by email what happens to their order | Met; no production mail server yet |
| BR-020 | Marketing can run coupons and show offers | Partly: excluded categories and brands have no effect at checkout |

The [traceability matrix](../02-product/REQUIREMENTS_TRACEABILITY_MATRIX.md) links each one to functions, modules, processes, APIs, tables and tests.

## Business rules and processes

- [Business rules](BUSINESS_RULES.md)
- [Business process flows](BUSINESS_PROCESS_FLOWS.md)

## Constraints

- The owner is **not registered for GST**. Until then the seller's GSTIN stays empty and the shop charges no GST.
- Staff work happens in Django admin, not on shop pages (owner, 2026-12-12).
- Delhivery is the courier at launch; Shiprocket can be switched on later (owner, 2026-12-15).
- Delhivery gives no test key for our server, so its first real use is in production.
- The GitHub repository is public. No personal details or keys may be written into it.

## Assumptions

Nobody has confirmed these in writing.

- One seller, one currency, and one pickup address for all parcels.
- Delivery only inside India.
- A person is named for each role before launch. Today all owners of open items are role names.

## Risks

| Risk | Effect | What reduces it |
| --- | --- | --- |
| Tax or legal text is wrong | Penalties, wrong invoices | Review by an accountant and a lawyer ([PROD-006](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-006)) |
| The first live courier call fails | Orders cannot ship | One order to the owner's own address before opening ([PROD-003](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-003)) |
| The background worker stops | No invoices, emails or refund checks | Alerts that reach a person ([PROD-011](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-011)) |
| Data is lost | Orders and invoices gone | Continuous backup and a tested restore ([PROD-008](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-008)) |
| Staff share the superuser account | No control over who did what | Fix the role permissions ([PROD-080](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-080)) |

## Success criteria

The owner's gate after the soft launch: four to six weeks without an unexplained payment or stock difference and without an open critical or high defect, plus a written summary of use. Targets for sales or visitors are **not set**.

## Acceptance

The owner accepts the platform when every P0 and P1 item in the [launch blockers](../PRODUCTION_LAUNCH_BLOCKERS.md) is closed and the owner has personally seen one live order, one live refund and the restore evidence.
