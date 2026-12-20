# Requirements traceability matrix

Follows each business requirement to functions, modules, processes, API operations, tables and test cases.

- Business requirements: [BRD](../01-business/BRD.md#business-requirements)
- Functions: [functional requirements](FUNCTIONAL_REQUIREMENTS.md)
- Processes: [process catalogue](../05-processes/PROCESS_CATALOG.md)
- Test cases: [test cases](../10-testing/TEST_CASES.md)

A range such as "API-002 to 005" links to its first operation.

## BR-001: Customers can find, compare and buy products online, with or without an account

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-001 | [MOD-001](../04-modules/modules/accounts.md) | PROC-001 | [API-016](../07-api/api-modules/auth.md#api-016--post-apiv1authregister) to 018 | [DB-003](../06-database/tables/accounts.md#db-003--accountsuser) | TC-001, TC-002 |
| FR-002 | [MOD-001](../04-modules/modules/accounts.md) | PROC-002 | [API-006](../07-api/api-modules/auth.md#api-006--get-apiv1authcsrf) to 008, [API-011](../07-api/api-modules/auth.md#api-011--post-apiv1authmfadisable) to 013 | [DB-003](../06-database/tables/accounts.md#db-003--accountsuser) | TC-001, TC-003, TC-004 |
| FR-003 | [MOD-001](../04-modules/modules/accounts.md) | PROC-003 | [API-014](../07-api/api-modules/auth.md#api-014--post-apiv1authpassword-reset) to 015 | [DB-003](../06-database/tables/accounts.md#db-003--accountsuser) | TC-001 |
| FR-004 | [MOD-001](../04-modules/modules/accounts.md) | PROC-001 | [API-002](../07-api/api-modules/auth.md#api-002--get-apiv1authaddresses) to 005, [API-009](../07-api/api-modules/auth.md#api-009--get-apiv1authme) to 010 | [DB-004](../06-database/tables/accounts.md#db-004--accountsaddress) | TC-005 |
| FR-007 | [MOD-006](../04-modules/modules/catalog.md), [MOD-028](../04-modules/modules/storefront.md) | PROC-004 | [API-098](../07-api/api-modules/catalog.md#api-098--get-apiv1catalogbrands) to 099, [API-103](../07-api/api-modules/catalog.md#api-103--get-apiv1catalogfacets) to 107 | [DB-045](../06-database/tables/catalog.md#db-045--catalogproduct), [DB-049](../06-database/tables/catalog.md#db-049--catalogproductvariant), [DB-048](../06-database/tables/catalog.md#db-048--catalogcategory), [DB-044](../06-database/tables/catalog.md#db-044--catalogbrand) | TC-008 |
| FR-008 | [MOD-006](../04-modules/modules/catalog.md), [MOD-028](../04-modules/modules/storefront.md) | PROC-004 | [API-100](../07-api/api-modules/catalog.md#api-100--get-apiv1catalogcompare) | [DB-045](../06-database/tables/catalog.md#db-045--catalogproduct), [DB-050](../06-database/tables/catalog.md#db-050--catalogattributevalue) | TC-008 |
| FR-009 | [MOD-006](../04-modules/modules/catalog.md) | PROC-004 | [API-066](../07-api/api-modules/catalog.md#api-066--get-apiv1admincatalogcompatibility-rules) to 071, [API-101](../07-api/api-modules/catalog.md#api-101--get-apiv1catalogcompatibilitycheck) to 102, [API-106](../07-api/api-modules/catalog.md#api-106--get-apiv1catalogproductsslugslugcompatible) | [DB-006](../06-database/tables/catalog.md#db-006--catalogproductcompatibility), [DB-062](../06-database/tables/catalog.md#db-062--catalogcompatibilityrule) | TC-009 |
| FR-010 | [MOD-006](../04-modules/modules/catalog.md), [MOD-007](../04-modules/modules/media_master.md) | PROC-025, PROC-027 | [API-079](../07-api/api-modules/catalog.md#api-079--get-apiv1admincatalogproducts) to 090 | [DB-045](../06-database/tables/catalog.md#db-045--catalogproduct), [DB-049](../06-database/tables/catalog.md#db-049--catalogproductvariant), [DB-040](../06-database/tables/media_master.md#db-040--media_mastermediaasset) | TC-010, TC-011 |
| FR-011 | [MOD-012](../04-modules/modules/cart.md) | PROC-004 | [API-045](../07-api/api-modules/cart.md#api-045--get-apiv1cart) to 049, [API-351](../07-api/api-modules/wishlist.md#api-351--get-apiv1wishlist) to 353 | [DB-085](../06-database/tables/cart.md#db-085--cartcart), [DB-086](../06-database/tables/cart.md#db-086--cartcartitem), [DB-087](../06-database/tables/cart.md#db-087--cartwishlistitem) | TC-012 |
| FR-013 | [MOD-013](../04-modules/modules/checkout.md) | PROC-005 | [API-110](../07-api/api-modules/checkout.md#api-110--post-apiv1checkoutsessions) to 111 | [DB-095](../06-database/tables/checkout.md#db-095--checkoutcheckoutsession), [DB-043](../06-database/tables/checkout.md#db-043--checkoutseller) | TC-016 |
| FR-022 | [MOD-014](../04-modules/modules/orders.md), [MOD-018](../04-modules/modules/shipping.md) | PROC-009 | [API-219](../07-api/api-modules/orders.md#api-219--get-apiv1orders) to 223 | [DB-089](../06-database/tables/orders.md#db-089--ordersorder), [DB-092](../06-database/tables/orders.md#db-092--ordersorderstatushistory) | TC-025, TC-029 |

## BR-002: Prices and taxes are right for a seller in India, registered for GST or not

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-013 | [MOD-013](../04-modules/modules/checkout.md) | PROC-005 | [API-110](../07-api/api-modules/checkout.md#api-110--post-apiv1checkoutsessions) to 111 | [DB-095](../06-database/tables/checkout.md#db-095--checkoutcheckoutsession), [DB-043](../06-database/tables/checkout.md#db-043--checkoutseller) | TC-016 |
| FR-014 | [MOD-013](../04-modules/modules/checkout.md), [MOD-016](../04-modules/modules/invoices.md) | PROC-005 | [API-108](../07-api/api-modules/checkout.md#api-108--get-apiv1admincheckoutseller-settings) to 109 | [DB-043](../06-database/tables/checkout.md#db-043--checkoutseller) | TC-017 |
| FR-015 | [MOD-009](../04-modules/modules/tax.md) | PROC-027 | [API-325](../07-api/api-modules/tax.md#api-325--get-apiv1admintaxcategories) to 344 | [DB-064](../06-database/tables/tax.md#db-064--taxtaxrate), [DB-065](../06-database/tables/tax.md#db-065--taxhsncode), [DB-052](../06-database/tables/tax.md#db-052--taxproducttaxmapping) | TC-019 |
| FR-016 | [MOD-008](../04-modules/modules/pricing.md) | PROC-027 | [API-228](../07-api/api-modules/pricing.md#api-228--get-apiv1adminpricingcost-prices) to 241, [API-247](../07-api/api-modules/pricing.md#api-247--get-apiv1pricingresolve) | [DB-129](../06-database/tables/pricing.md#db-129--pricingpricelist), [DB-055](../06-database/tables/pricing.md#db-055--pricingpricelistitem), [DB-133](../06-database/tables/pricing.md#db-133--pricingpricingrule) | TC-020 |

## BR-003: Money is taken and returned exactly once, and every difference is noticed

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-018 | [MOD-015](../04-modules/modules/payments.md), [MOD-005](../04-modules/modules/integrations.md) | PROC-006 | [API-225](../07-api/api-modules/payments.md#api-225--post-apiv1paymentsordersstrorder_numberinitiate) to 226 | [DB-096](../06-database/tables/payments.md#db-096--paymentspayment), [DB-099](../06-database/tables/payments.md#db-099--paymentspaymentevent) | TC-021, TC-022, TC-024 |
| FR-019 | [MOD-015](../04-modules/modules/payments.md) | PROC-006 | [API-227](../07-api/api-modules/payments.md#api-227--post-apiv1paymentswebhook) | [DB-099](../06-database/tables/payments.md#db-099--paymentspaymentevent) | TC-021 |
| FR-020 | [MOD-015](../04-modules/modules/payments.md) | PROC-007 | — | [DB-096](../06-database/tables/payments.md#db-096--paymentspayment), [DB-089](../06-database/tables/orders.md#db-089--ordersorder) | TC-021, TC-048 |
| FR-021 | [MOD-015](../04-modules/modules/payments.md) | PROC-023 | [API-224](../07-api/api-modules/payments.md#api-224--get-apiv1adminpaymentsreconciliation) | [DB-098](../06-database/tables/payments.md#db-098--paymentsreconciliationmismatch) | TC-021, TC-023 |
| FR-023 | [MOD-014](../04-modules/modules/orders.md), [MOD-015](../04-modules/modules/payments.md) | PROC-010 | [API-218](../07-api/api-modules/orders.md#api-218--post-apiv1adminordersintorder_idtransition), [API-221](../07-api/api-modules/orders.md#api-221--post-apiv1ordersstrorder_numbercancel), [API-319](../07-api/api-modules/support.md#api-319--post-apiv1supportservice-requestsuuidrequest_idtransition) | [DB-089](../06-database/tables/orders.md#db-089--ordersorder), [DB-097](../06-database/tables/payments.md#db-097--paymentsrefund) | TC-023, TC-025 |

## BR-004: The shop never sells stock it does not have

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-012 | [MOD-011](../04-modules/modules/inventory.md), [MOD-012](../04-modules/modules/cart.md) | PROC-004 | [API-047](../07-api/api-modules/cart.md#api-047--post-apiv1cartitems) | [DB-077](../06-database/tables/inventory.md#db-077--inventoryinventoryreservation), [DB-074](../06-database/tables/inventory.md#db-074--inventoryinventorylevel) | TC-013 |
| FR-020 | [MOD-015](../04-modules/modules/payments.md) | PROC-007 | — | [DB-096](../06-database/tables/payments.md#db-096--paymentspayment), [DB-089](../06-database/tables/orders.md#db-089--ordersorder) | TC-021, TC-048 |
| FR-053 | [MOD-011](../04-modules/modules/inventory.md) | PROC-021 | [API-151](../07-api/api-modules/inventory.md#api-151--get-apiv1admininventoryadjustments) to 153, [API-158](../07-api/api-modules/inventory.md#api-158--get-apiv1admininventorylevels) to 160, [API-171](../07-api/api-modules/inventory.md#api-171--get-apiv1admininventorystock) to 172 | [DB-009](../06-database/tables/inventory.md#db-009--inventoryinventoryadjustment), [DB-074](../06-database/tables/inventory.md#db-074--inventoryinventorylevel), [DB-073](../06-database/tables/inventory.md#db-073--inventorywarehouselocation) | TC-013, TC-015 |
| FR-055 | [MOD-011](../04-modules/modules/inventory.md) | PROC-024 | [API-165](../07-api/api-modules/inventory.md#api-165--get-apiv1admininventoryreorder-rules) to 167 | [DB-008](../06-database/tables/inventory.md#db-008--inventoryinventorymovement), [DB-078](../06-database/tables/inventory.md#db-078--inventoryreorderrule) | TC-014, TC-048 |

## BR-005: Parcels are sent across India and customers can follow them

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-027 | [MOD-018](../04-modules/modules/shipping.md), [MOD-005](../04-modules/modules/integrations.md) | PROC-009 | [API-300](../07-api/api-modules/shipping.md#api-300--post-apiv1adminshippingshipments) | [DB-101](../06-database/tables/shipping.md#db-101--shippingshipment), [DB-102](../06-database/tables/shipping.md#db-102--shippingshipmentitem) | TC-028 |
| FR-028 | [MOD-018](../04-modules/modules/shipping.md) | PROC-009 | [API-301](../07-api/api-modules/shipping.md#api-301--post-apiv1shippingwebhook) | [DB-103](../06-database/tables/shipping.md#db-103--shippingtrackingevent) | TC-029 |
| FR-029 | [MOD-018](../04-modules/modules/shipping.md) | PROC-005 | — | [DB-105](../06-database/tables/shipping.md#db-105--shippingdeliveryarea) | TC-029 |

## BR-006: Every paid order has a correct invoice, and every refund a credit note

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-024 | [MOD-016](../04-modules/modules/invoices.md) | PROC-008 | [API-181](../07-api/api-modules/invoices.md#api-181--get-apiv1admininvoicesexport-csv) to 185 | [DB-107](../06-database/tables/invoices.md#db-107--invoicesinvoice), [DB-106](../06-database/tables/invoices.md#db-106--invoicesinvoicecounter) | TC-026 |
| FR-025 | [MOD-016](../04-modules/modules/invoices.md), [MOD-015](../04-modules/modules/payments.md) | PROC-010, PROC-011 | [API-293](../07-api/api-modules/returns.md#api-293--post-apiv1adminreturnsintreturn_idinspect) | [DB-108](../06-database/tables/invoices.md#db-108--invoicescreditnote), [DB-097](../06-database/tables/payments.md#db-097--paymentsrefund) | TC-023, TC-026 |

## BR-007: Customers can have their own 3D files printed at an agreed price

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-033 | [MOD-020](../04-modules/modules/printing.md) | PROC-013 | [API-256](../07-api/api-modules/printing.md#api-256--get-apiv1printingfiles) to 263, [API-274](../07-api/api-modules/printing.md#api-274--post-apiv1printinguploadsinit) | [DB-013](../06-database/tables/printing.md#db-013--printingmodelfile) | TC-032 |
| FR-034 | [MOD-020](../04-modules/modules/printing.md), [MOD-008](../04-modules/modules/pricing.md) | PROC-014 | [API-246](../07-api/api-modules/pricing.md#api-246--post-apiv1pricingestimate), [API-259](../07-api/api-modules/printing.md#api-259--post-apiv1printingfilesuuidfile_idconfigure), [API-264](../07-api/api-modules/printing.md#api-264--get-apiv1printingoptions) | [DB-116](../06-database/tables/printing.md#db-116--printingmodelconfiguration), [DB-017](../06-database/tables/pricing.md#db-017--pricingpricingconfigversion) | TC-020, TC-033 |
| FR-035 | [MOD-021](../04-modules/modules/quotations.md) | PROC-014 | [API-281](../07-api/api-modules/quotations.md#api-281--get-apiv1quotations) to 287 | [DB-019](../06-database/tables/quotations.md#db-019--quotationsquoterequest), [DB-135](../06-database/tables/quotations.md#db-135--quotationsquotestatushistory) | TC-035 |
| FR-036 | [MOD-021](../04-modules/modules/quotations.md) | PROC-014 | [API-288](../07-api/api-modules/quotations.md#api-288--get-apiv1quotationsadmin) to 291 | [DB-019](../06-database/tables/quotations.md#db-019--quotationsquoterequest) | TC-035 |

## BR-008: Customers can order personalised products and approve the design first

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-038 | [MOD-020](../04-modules/modules/printing.md) | PROC-015 | [API-249](../07-api/api-modules/printing.md#api-249--post-apiv1printingadminpersonalisedordersuuidorder_idpreview) to 250, [API-265](../07-api/api-modules/printing.md#api-265--get-apiv1printingpersonalisedassetsuuidasset_iddownload-url) to 273 | [DB-014](../06-database/tables/printing.md#db-014--printingpersonalisedorder), [DB-016](../06-database/tables/printing.md#db-016--printingdesignrevision) | TC-034 |

## BR-009: The workshop knows what to print, on which printer, and checks quality

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-039 | [MOD-022](../04-modules/modules/manufacturing.md) | PROC-016 | [API-187](../07-api/api-modules/manufacturing.md#api-187--get-apiv1manufacturingjobs) to 196, [API-200](../07-api/api-modules/manufacturing.md#api-200--get-apiv1manufacturingprinters) to 206 | [DB-021](../06-database/tables/manufacturing.md#db-021--manufacturingprintjob), [DB-136](../06-database/tables/manufacturing.md#db-136--manufacturingprinter), [DB-137](../06-database/tables/manufacturing.md#db-137--manufacturingspool) | TC-036 |
| FR-040 | [MOD-022](../04-modules/modules/manufacturing.md) | PROC-016 | [API-191](../07-api/api-modules/manufacturing.md#api-191--post-apiv1manufacturingjobsuuidjob_idinspect) to 192, [API-194](../07-api/api-modules/manufacturing.md#api-194--post-apiv1manufacturingjobsuuidjob_idreprint) | [DB-023](../06-database/tables/manufacturing.md#db-023--manufacturingqualityinspection), [DB-024](../06-database/tables/manufacturing.md#db-024--manufacturingpackingchecklist) | TC-037 |
| FR-041 | [MOD-022](../04-modules/modules/manufacturing.md) | PROC-016 | [API-186](../07-api/api-modules/manufacturing.md#api-186--get-apiv1manufacturingdashboard), [API-198](../07-api/api-modules/manufacturing.md#api-198--get-apiv1manufacturingordersintorder_idmargin) | [DB-138](../06-database/tables/manufacturing.md#db-138--manufacturingjobcostrecord) | TC-037 |

## BR-010: Companies can buy with agreed prices, quotes and purchase orders

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-042 | [MOD-023](../04-modules/modules/b2b.md) | PROC-017 | [API-024](../07-api/api-modules/b2b.md#api-024--post-apiv1b2badminorganisationsuuidorg_idverify), [API-044](../07-api/api-modules/b2b.md#api-044--post-apiv1b2borganisationsregister) | [DB-025](../06-database/tables/b2b.md#db-025--b2borganisation), [DB-026](../06-database/tables/b2b.md#db-026--b2borganisationmembership) | TC-038 |
| FR-043 | [MOD-023](../04-modules/modules/b2b.md), [MOD-008](../04-modules/modules/pricing.md) | PROC-017 | [API-023](../07-api/api-modules/b2b.md#api-023--post-apiv1b2badminorganisationsuuidorg_idprices), [API-031](../07-api/api-modules/b2b.md#api-031--get-apiv1b2borganisationsuuidorg_idprices) | [DB-140](../06-database/tables/b2b.md#db-140--b2borganisationpricelistitem), [DB-141](../06-database/tables/b2b.md#db-141--b2bbulkpricetier) | TC-038 |
| FR-044 | [MOD-023](../04-modules/modules/b2b.md) | PROC-018 | [API-026](../07-api/api-modules/b2b.md#api-026--post-apiv1b2badminrfqsuuidrfq_idquote), [API-036](../07-api/api-modules/b2b.md#api-036--get-apiv1b2borganisationsuuidorg_idrfqs) to 041 | [DB-027](../06-database/tables/b2b.md#db-027--b2brequestforquote), [DB-142](../06-database/tables/b2b.md#db-142--b2brfqlineitem), [DB-030](../06-database/tables/b2b.md#db-030--b2brfqmessage) | TC-039 |
| FR-045 | [MOD-023](../04-modules/modules/b2b.md) | PROC-018 | [API-032](../07-api/api-modules/b2b.md#api-032--get-apiv1b2borganisationsuuidorg_idpurchase-orders) to 035, [API-164](../07-api/api-modules/inventory.md#api-164--get-apiv1admininventorypurchase-orders) | [DB-028](../06-database/tables/b2b.md#db-028--b2bpurchaseorder), [DB-143](../06-database/tables/b2b.md#db-143--b2bpurchaseorderlineitem) | TC-039 |

## BR-011: Customers can return goods, get a refund and use a warranty

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-023 | [MOD-014](../04-modules/modules/orders.md), [MOD-015](../04-modules/modules/payments.md) | PROC-010 | [API-218](../07-api/api-modules/orders.md#api-218--post-apiv1adminordersintorder_idtransition), [API-221](../07-api/api-modules/orders.md#api-221--post-apiv1ordersstrorder_numbercancel), [API-319](../07-api/api-modules/support.md#api-319--post-apiv1supportservice-requestsuuidrequest_idtransition) | [DB-089](../06-database/tables/orders.md#db-089--ordersorder), [DB-097](../06-database/tables/payments.md#db-097--paymentsrefund) | TC-023, TC-025 |
| FR-030 | [MOD-019](../04-modules/modules/returns.md) | PROC-011 | [API-294](../07-api/api-modules/returns.md#api-294--get-apiv1returns) to 298 | [DB-100](../06-database/tables/returns.md#db-100--returnsreturnrequest), [DB-110](../06-database/tables/returns.md#db-110--returnsreturnphoto) | TC-030 |
| FR-031 | [MOD-019](../04-modules/modules/returns.md), [MOD-015](../04-modules/modules/payments.md), [MOD-011](../04-modules/modules/inventory.md) | PROC-011 | [API-292](../07-api/api-modules/returns.md#api-292--post-apiv1adminreturnsintreturn_idapprove) to 293 | [DB-100](../06-database/tables/returns.md#db-100--returnsreturnrequest), [DB-097](../06-database/tables/payments.md#db-097--paymentsrefund) | TC-030 |
| FR-032 | [MOD-019](../04-modules/modules/returns.md) | PROC-012 | [API-349](../07-api/api-modules/warranty.md#api-349--post-apiv1warrantyclaims) to 350 | [DB-111](../06-database/tables/returns.md#db-111--returnswarrantyregistration), [DB-112](../06-database/tables/returns.md#db-112--returnswarrantyclaim) | TC-031 |

## BR-012: Customers get help and services within a promised time

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-046 | [MOD-024](../04-modules/modules/support.md) | PROC-019 | [API-311](../07-api/api-modules/support.md#api-311--get-apiv1supportattachmentsintattachment_iddownload-link) to 312, [API-320](../07-api/api-modules/support.md#api-320--get-apiv1supporttickets) to 324 | [DB-032](../06-database/tables/support.md#db-032--supportsupportticket), [DB-033](../06-database/tables/support.md#db-033--supportticketmessage), [DB-034](../06-database/tables/support.md#db-034--supportticketattachment) | TC-040 |
| FR-047 | [MOD-024](../04-modules/modules/support.md) | PROC-019 | [API-302](../07-api/api-modules/support.md#api-302--get-apiv1supportadminassignment-rules) to 305, [API-308](../07-api/api-modules/support.md#api-308--post-apiv1supportadminsla-check) to 310 | [DB-032](../06-database/tables/support.md#db-032--supportsupportticket), [DB-035](../06-database/tables/support.md#db-035--supportticketassignmentrule) | TC-040 |
| FR-048 | [MOD-024](../04-modules/modules/support.md) | PROC-020 | [API-316](../07-api/api-modules/support.md#api-316--get-apiv1supportservice-requests) to 319 | [DB-036](../06-database/tables/support.md#db-036--supportservicerequest) | TC-041 |
| FR-049 | [MOD-024](../04-modules/modules/support.md) | PROC-019 | [API-306](../07-api/api-modules/support.md#api-306--post-apiv1supportadminkb), [API-314](../07-api/api-modules/support.md#api-314--get-apiv1supportkb) to 315 | [DB-145](../06-database/tables/support.md#db-145--supporthelparticle) | TC-041 |

## BR-013: Staff can change website content without a developer

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-050 | [MOD-027](../04-modules/modules/editorial.md), [MOD-026](../04-modules/modules/cms.md) | PROC-025 | [API-112](../07-api/api-modules/cms.md#api-112--get-apiv1cmsadminbanners) to 147 | [DB-038](../06-database/tables/cms.md#db-038--cmspage), [DB-039](../06-database/tables/cms.md#db-039--cmsblogpost), [DB-149](../06-database/tables/editorial.md#db-149--editorialeditorialhomepage) | TC-043, TC-044 |
| FR-051 | [MOD-026](../04-modules/modules/cms.md) | PROC-025 | [API-120](../07-api/api-modules/cms.md#api-120--get-apiv1cmsadminpages) to 124, [API-130](../07-api/api-modules/cms.md#api-130--get-apiv1cmslegal) | [DB-038](../06-database/tables/cms.md#db-038--cmspage) | TC-043 |

## BR-014: Each staff member can do their own work and nothing else, and it is recorded

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-002 | [MOD-001](../04-modules/modules/accounts.md) | PROC-002 | [API-006](../07-api/api-modules/auth.md#api-006--get-apiv1authcsrf) to 008, [API-011](../07-api/api-modules/auth.md#api-011--post-apiv1authmfadisable) to 013 | [DB-003](../06-database/tables/accounts.md#db-003--accountsuser) | TC-001, TC-003, TC-004 |
| FR-005 | [MOD-001](../04-modules/modules/accounts.md), [MOD-004](../04-modules/modules/common.md) | PROC-002 | [API-345](../07-api/api-modules/users.md#api-345--get-apiv1adminusers) to 348 | [DB-003](../06-database/tables/accounts.md#db-003--accountsuser) | TC-006, TC-056 |
| FR-006 | [MOD-002](../04-modules/modules/audit.md) | PROC-002 | [API-001](../07-api/api-modules/audit-logs.md#api-001--get-apiv1adminaudit-logs) | [DB-005](../06-database/tables/audit.md#db-005--auditauditlog) | TC-007 |

## BR-015: Customer data and files are protected and kept no longer than needed

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-037 | [MOD-020](../04-modules/modules/printing.md) | PROC-013 | — | [DB-013](../06-database/tables/printing.md#db-013--printingmodelfile), [DB-115](../06-database/tables/printing.md#db-115--printingprintingstoragesettings) | TC-033 |
| FR-051 | [MOD-026](../04-modules/modules/cms.md) | PROC-025 | [API-120](../07-api/api-modules/cms.md#api-120--get-apiv1cmsadminpages) to 124, [API-130](../07-api/api-modules/cms.md#api-130--get-apiv1cmslegal) | [DB-038](../06-database/tables/cms.md#db-038--cmspage) | TC-043 |
| FR-060 | [MOD-001](../04-modules/modules/accounts.md) | — | — | — | — |

## BR-016: The accountant gets complete figures for each period

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-026 | [MOD-017](../04-modules/modules/accounting.md) | PROC-026 | — | [DB-042](../06-database/tables/accounting.md#db-042--accountingaccountingexport) | TC-027 |

## BR-017: Staff control warehouses, suppliers and buying

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-053 | [MOD-011](../04-modules/modules/inventory.md) | PROC-021 | [API-151](../07-api/api-modules/inventory.md#api-151--get-apiv1admininventoryadjustments) to 153, [API-158](../07-api/api-modules/inventory.md#api-158--get-apiv1admininventorylevels) to 160, [API-171](../07-api/api-modules/inventory.md#api-171--get-apiv1admininventorystock) to 172 | [DB-009](../06-database/tables/inventory.md#db-009--inventoryinventoryadjustment), [DB-074](../06-database/tables/inventory.md#db-074--inventoryinventorylevel), [DB-073](../06-database/tables/inventory.md#db-073--inventorywarehouselocation) | TC-013, TC-015 |
| FR-054 | [MOD-011](../04-modules/modules/inventory.md) | PROC-022 | [API-177](../07-api/api-modules/inventory.md#api-177--get-apiv1admininventorytransfers) | [DB-010](../06-database/tables/inventory.md#db-010--inventoryinventorytransfer) | TC-015 |
| FR-055 | [MOD-011](../04-modules/modules/inventory.md) | PROC-024 | [API-165](../07-api/api-modules/inventory.md#api-165--get-apiv1admininventoryreorder-rules) to 167 | [DB-008](../06-database/tables/inventory.md#db-008--inventoryinventorymovement), [DB-078](../06-database/tables/inventory.md#db-078--inventoryreorderrule) | TC-014, TC-048 |
| FR-056 | [MOD-011](../04-modules/modules/inventory.md) | PROC-024 | [API-156](../07-api/api-modules/inventory.md#api-156--get-apiv1admininventorygoods-receipts), [API-164](../07-api/api-modules/inventory.md#api-164--get-apiv1admininventorypurchase-orders), [API-175](../07-api/api-modules/inventory.md#api-175--get-apiv1admininventorysuppliers) to 176 | [DB-079](../06-database/tables/inventory.md#db-079--inventorysupplier), [DB-011](../06-database/tables/inventory.md#db-011--inventorypurchaseorder), [DB-012](../06-database/tables/inventory.md#db-012--inventorygoodsreceipt) | TC-015 |

## BR-018: The shop keeps running, and can be restored after a failure

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-057 | [MOD-004](../04-modules/modules/common.md) | PROC-025 | [API-149](../07-api/api-modules/flags.md#api-149--get-apiv1adminflags) to 150 | [DB-001](../06-database/tables/common.md#db-001--commonfeatureflag) | TC-045 |
| FR-058 | [MOD-004](../04-modules/modules/common.md) | PROC-023 | — | [DB-002](../06-database/tables/common.md#db-002--commondeadlettertask) | TC-047 |
| FR-061 | [MOD-003](../04-modules/modules/events.md) | PROC-005 | — | [DB-041](../06-database/tables/events.md#db-041--eventsdomainevent) | TC-061 |

## BR-019: Customers are told by email what happens to their order

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-022 | [MOD-014](../04-modules/modules/orders.md), [MOD-018](../04-modules/modules/shipping.md) | PROC-009 | [API-219](../07-api/api-modules/orders.md#api-219--get-apiv1orders) to 223 | [DB-089](../06-database/tables/orders.md#db-089--ordersorder), [DB-092](../06-database/tables/orders.md#db-092--ordersorderstatushistory) | TC-025, TC-029 |
| FR-052 | [MOD-025](../04-modules/modules/notifications.md) | PROC-008 | [API-214](../07-api/api-modules/notifications.md#api-214--get-apiv1adminnotificationslogs) to 216 | [DB-114](../06-database/tables/notifications.md#db-114--notificationsnotificationlog), [DB-113](../06-database/tables/notifications.md#db-113--notificationsemailtemplate) | TC-042 |
| FR-059 | [MOD-025](../04-modules/modules/notifications.md), [MOD-005](../04-modules/modules/integrations.md) | — | — | — | — |

## BR-020: Marketing can run coupons and show offers

| Function | Module | Process | API | Tables | Tests |
| --- | --- | --- | --- | --- | --- |
| FR-017 | [MOD-010](../04-modules/modules/promotions.md), [MOD-013](../04-modules/modules/checkout.md) | PROC-005 | [API-275](../07-api/api-modules/promotions.md#api-275--get-apiv1adminpromotionscoupons) to 280 | [DB-093](../06-database/tables/promotions.md#db-093--promotionscoupon), [DB-094](../06-database/tables/promotions.md#db-094--promotionscouponredemption) | TC-018 |

## Gaps

**Requirements without working code**

- FR-059 (SMS): [PROD-018](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-018)
- FR-060 (delete account, download data): [PROD-091](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-091)

**Partially implemented requirements**

| Function | What is missing | Launch item |
| --- | --- | --- |
| FR-005 | Resolved 2026-12-20: each role opens its own admin screens, without delete | [PROD-080](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-080) |
| FR-015, FR-016 | Checkout does not use tax mappings and price lists | [PROD-093](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-093) |
| FR-017 | Coupon exclusions have no effect at checkout | [PROD-083](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-083) |
| FR-024 | Invoice number too long | [PROD-047](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-047) |
| FR-032 | A shop page for registration and claims | [PROD-081](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-081) |
| FR-038 | Price, payment and preview screen | [PROD-099](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-099), [PROD-081](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-081) |
| FR-044, FR-045 | Screens; stock | [PROD-081](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-081), [PROD-048](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-048) |
| FR-047 | Reply screen; scheduled deadline check | [PROD-081](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-081), [PROD-084](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-084) |
| FR-056 | Receiving goods | [PROD-050](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-050) |
| FR-061 | A consumer for the events | None: not needed for launch |

**Operations not linked to a function above**

These 79 operations serve several functions or only staff tools, so no single requirement owns them.

| Area | Operations |
| --- | --- |
| [b2b](../07-api/api-modules/b2b.md) | [API-019](../07-api/api-modules/b2b.md#api-019--post-apiv1b2badminbulk-tiers) to 022, [API-025](../07-api/api-modules/b2b.md#api-025--get-apiv1b2badminreports), [API-027](../07-api/api-modules/b2b.md#api-027--post-apiv1b2benquiries) to 030, [API-042](../07-api/api-modules/b2b.md#api-042--get-apiv1b2borganisationsuuidorg_idstatement) to 043 |
| [catalog](../07-api/api-modules/catalog.md) | [API-050](../07-api/api-modules/catalog.md#api-050--get-apiv1admincatalogattribute-definitions) to 065, [API-072](../07-api/api-modules/catalog.md#api-072--get-apiv1admincatalogproduct-compatibilities) to 078, [API-091](../07-api/api-modules/catalog.md#api-091--get-apiv1admincatalogvariant-compatibilities) to 097 |
| [docs](../07-api/api-modules/docs.md) | [API-148](../07-api/api-modules/docs.md#api-148--get-apidocs) |
| [inventory](../07-api/api-modules/inventory.md) | [API-154](../07-api/api-modules/inventory.md#api-154--get-apiv1admininventorybatches) to 155, [API-157](../07-api/api-modules/inventory.md#api-157--get-apiv1admininventoryledger), [API-161](../07-api/api-modules/inventory.md#api-161--get-apiv1admininventorymovements) to 163, [API-168](../07-api/api-modules/inventory.md#api-168--get-apiv1admininventoryreservations) to 170, [API-173](../07-api/api-modules/inventory.md#api-173--get-apiv1admininventorysupplier-products) to 174, [API-178](../07-api/api-modules/inventory.md#api-178--get-apiv1admininventorywarehouses) to 180 |
| [manufacturing](../07-api/api-modules/manufacturing.md) | [API-197](../07-api/api-modules/manufacturing.md#api-197--get-apiv1manufacturingordersintorder_idcustomer-status), [API-199](../07-api/api-modules/manufacturing.md#api-199--post-apiv1manufacturingordersintorder_idship) |
| [media](../07-api/api-modules/media.md) | [API-207](../07-api/api-modules/media.md#api-207--get-apiv1adminmediaassets) to 213 |
| [orders](../07-api/api-modules/orders.md) | [API-217](../07-api/api-modules/orders.md#api-217--get-apiv1adminorders) |
| [pricing](../07-api/api-modules/pricing.md) | [API-242](../07-api/api-modules/pricing.md#api-242--get-apiv1pricingadminversions) to 245 |
| [printing](../07-api/api-modules/printing.md) | [API-248](../07-api/api-modules/printing.md#api-248--post-apiv1printingadminoptionsstroption_kind), [API-251](../07-api/api-modules/printing.md#api-251--get-apiv1printingadminprinters) to 255 |
| [schema](../07-api/api-modules/schema.md) | [API-299](../07-api/api-modules/schema.md#api-299--get-apischema) |
| [support](../07-api/api-modules/support.md) | [API-307](../07-api/api-modules/support.md#api-307--get-apiv1supportadminreports), [API-313](../07-api/api-modules/support.md#api-313--post-apiv1supportinbound-email) |

**Tests.** Every implemented function has at least one test case. No test runs against a live provider; see the [testing strategy](../10-testing/TESTING_STRATEGY.md).
