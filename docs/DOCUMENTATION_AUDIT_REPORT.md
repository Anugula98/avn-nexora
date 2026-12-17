# Documentation audit report

Review of all Markdown files of the project, done on 2026-12-17 on branch `account-pages`, commit `67ea814`. The inventory says for each document how far its statements were compared with the code, and what was decided.

## Result

- **Before:** 94 documents in `docs/` without folders, many of them 5 to 20 lines long, with the same subject in several places. Average quality 52 of 100 (own judgement).
- **Now:** 188 current pages in 14 subject folders. Database, API and module references are generated from the code.
- **One list** for the launch: [production launch blockers](PRODUCTION_LAUNCH_BLOCKERS.md). It says **NO-GO**.
- **Nothing was lost:** replaced documents are in the [archive](archive/2026-12-17/README.md) with a link to their successor.
- **No application code, migration or production setting was changed.**

## How it was done

| Step | How |
| --- | --- |
| Find | All Markdown files from git and from the disk, without installed libraries |
| Compare | Models, migrations, routes, permissions, settings, schedules and admin screens were read by program or by hand |
| Test | Backend and shop tests were run; four suspected faults were proved with a throwaway test |
| Write | Requirements, processes and guides by hand; references by generator |
| Check | `backend/scripts/validate_docs.py`, and the generators with `--check` |

**Accuracy** means: *Verified*: the main statements were compared with the code. *Partially verified*: some were compared. *Unverified*: history or claims that cannot be checked today. **Score** is a judgement of usefulness, correctness and completeness before the review.

## Decisions

| Action | Documents |
| --- | --- |
| Merge | 55 |
| Archive | 21 |
| Rewrite | 7 |
| Move | 6 |
| Split | 3 |
| Keep | 1 |
| Replace | 1 |

*Merge, Split, Move, Rewrite, Replace*: the content lives on in the document named under "Now", and the old text is in the archive. *Archive*: history only. *Keep*: unchanged. Nothing was deleted without a successor.

## Inventory: `docs/`

| File path | Title | Category | Score | Accuracy | Status | Action | Now | Remark |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `docs/ACCOUNTING_EXPORT.md` | Accounting export | Finance | 88 | Verified | Current | Keep | [ACCOUNTING_EXPORT.md](ACCOUNTING_EXPORT.md) | A test reads this file, so it stays |
| `docs/ADMIN_GUIDE.md` | Admin Guide — AVN Nexora | Operations | 25 | Partially verified | Outdated | Merge | [ADMINISTRATION_GUIDE.md](12-operations/ADMINISTRATION_GUIDE.md) | Pointed to API routes; the owner wants Django admin |
| `docs/API_DOCUMENTATION.md` | API reference | API | 60 | Partially verified | Outdated | Replace | [API_CATALOG.md](07-api/API_CATALOG.md) | Only listed routes; now generated with purpose, access and examples |
| `docs/ARCHITECTURE.md` | AVN Nexora Architecture (v1) | Architecture | 72 | Partially verified | Incomplete | Merge | [TECHNICAL_ARCHITECTURE.md](03-architecture/TECHNICAL_ARCHITECTURE.md) | Listed 3 of 27 modules; policies were correct and are kept |
| `docs/BAMBU_LAB_INTEGRATION.md` | Bambu Lab Printer Integration Policy | Architecture | 55 | Partially verified | Current | Merge | [INTEGRATION_ARCHITECTURE.md](03-architecture/INTEGRATION_ARCHITECTURE.md) |  |
| `docs/DATABASE_ERD.md` | Database ERD | Database | 85 | Verified | Current | Move | [ENTITY_RELATIONSHIP_DIAGRAM.md](06-database/ENTITY_RELATIONSHIP_DIAGRAM.md) | Generated |
| `docs/DEPLOYMENT.md` | Deployment | DevOps | 80 | Partially verified | Partly outdated | Split | [DEPLOYMENT_GUIDE.md](11-devops/DEPLOYMENT_GUIDE.md) | Said that emails are lost and retried 3 times; changed in the code since |
| `docs/F1_REPORT.md` | F1 — Schema hardening: session report | History | 80 | Partially verified | Historical | Archive | [PROJECT_ROADMAP.md](13-project-management/PROJECT_ROADMAP.md) |  |
| `docs/F2_REPORT.md` | F2 report: frontend baseline and repair (2026-12-10) | History | 80 | Partially verified | Historical | Archive | [PROJECT_ROADMAP.md](13-project-management/PROJECT_ROADMAP.md) |  |
| `docs/F3_REPORT.md` | F3 report: end-to-end, accessibility and performance (2026-12-10) | History | 82 | Partially verified | Historical | Archive | [TEST_RUN_HISTORY.md](10-testing/TEST_RUN_HISTORY.md) |  |
| `docs/F4_REPORT.md` | F4 report: documentation, operations evidence, security pass, launch gate | History | 82 | Partially verified | Historical | Archive | [TEST_RUN_HISTORY.md](10-testing/TEST_RUN_HISTORY.md) |  |
| `docs/FEATURE_MATRIX.md` | AVN Nexora Feature Matrix | Product | 30 | Partially verified | Outdated | Rewrite | [FEATURE_CATALOG.md](02-product/FEATURE_CATALOG.md) | Counted 11 roles; there are 12 |
| `docs/FRD.md` | Functional Requirements Document (FRD) — AVN Nexora | Product | 20 | Partially verified | Incomplete | Rewrite | [FUNCTIONAL_REQUIREMENTS.md](02-product/FUNCTIONAL_REQUIREMENTS.md) | 10 lines without numbers |
| `docs/IMPLEMENTATION_TRACKER.md` | AVN Nexora Implementation Tracker | History | 60 | Unverified | Outdated | Archive | [REQUIREMENTS_TRACEABILITY_MATRIX.md](02-product/REQUIREMENTS_TRACEABILITY_MATRIX.md) | Per-phase claims not checked again |
| `docs/INTEGRATIONS.md` | External integrations — status | Architecture | 88 | Verified | Current | Move | [INTEGRATION_ARCHITECTURE.md](03-architecture/INTEGRATION_ARCHITECTURE.md) |  |
| `docs/LAUNCH_GATE.md` | Launch gate: go / no-go | Launch | 85 | Verified | Current | Merge | [PRODUCTION_LAUNCH_BLOCKERS.md](PRODUCTION_LAUNCH_BLOCKERS.md) | L-01 to L-79 keep their number as PROD |
| `docs/OWNER_CHECKLIST.md` | Owner checklist before launch (A6) | Launch | 80 | Verified | Duplicate | Merge | [PRODUCTION_RENDER.md](11-devops/PRODUCTION_RENDER.md) | Repeated the launch gate |
| `docs/PERFORMANCE.md` | AVN Nexora Performance & Reliability (Phase 6C) | Testing | 50 | Partially verified | Outdated | Rewrite | [PERFORMANCE_TESTING.md](10-testing/PERFORMANCE_TESTING.md) | Named two routes that do not exist |
| `docs/PHASE_A_REPORT.md` | Final report: priority fixes and Phase A (PF, A1 to A6) | History | 78 | Partially verified | Historical | Archive | [PROJECT_ROADMAP.md](13-project-management/PROJECT_ROADMAP.md) | Lists L-49 and L-52 as open; both are fixed |
| `docs/PRD.md` | Product Requirements Document (PRD) — AVN Nexora | Product | 20 | Partially verified | Incomplete | Rewrite | [PRD.md](02-product/PRD.md) | 14 lines |
| `docs/PRODUCTION_READINESS.md` | Production readiness: feature status | Launch | 70 | Partially verified | Duplicate | Merge | [IMPLEMENTATION_PLAN.md](13-project-management/IMPLEMENTATION_PLAN.md) |  |
| `docs/PRODUCTION_RENDER.md` | Production on Render + Neon | DevOps | 90 | Verified | Current | Move | [PRODUCTION_RENDER.md](11-devops/PRODUCTION_RENDER.md) |  |
| `docs/README.md` | Documentation index | Index | 60 | Partially verified | Outdated | Rewrite | [README.md](README.md) |  |
| `docs/REDESIGN_STEP1.md` | Redesign, step 1: what will change | History | 70 | Partially verified | Historical | Archive | [DESIGN_SYSTEM.md](08-ui-ux/DESIGN_SYSTEM.md) |  |
| `docs/ROADMAP.md` | Roadmap | Project | 72 | Partially verified | Outdated | Merge | [PROJECT_ROADMAP.md](13-project-management/PROJECT_ROADMAP.md) |  |
| `docs/SECURITY.md` | Security | Security | 82 | Partially verified | Partly outdated | Split | [SECURITY_ARCHITECTURE.md](03-architecture/SECURITY_ARCHITECTURE.md) | Section 2 named L-15 as open; it is fixed |
| `docs/STAGING_RENDER.md` | Staging on Render + Neon | DevOps | 82 | Partially verified | Current | Move | [STAGING_RENDER.md](11-devops/STAGING_RENDER.md) |  |
| `docs/TESTING.md` | Testing Guide — AVN Nexora | Testing | 75 | Partially verified | Mixed | Split | [TESTING_STRATEGY.md](10-testing/TESTING_STRATEGY.md) | Guide and results were mixed |
| `docs/TRD.md` | Technical Requirements Document (TRD) — AVN Nexora | Architecture | 15 | Partially verified | Incomplete | Rewrite | [TRD.md](03-architecture/TRD.md) | 7 lines |
| `docs/USER_GUIDE.md` | User Guide — AVN Nexora | Operations | 15 | Partially verified | Incomplete | Rewrite | [USER_GUIDE.md](12-operations/USER_GUIDE.md) | 8 lines; STEP files were missing |
| `docs/api_integration.md` | Storefront API changes | API | 40 | Partially verified | Outdated | Merge | [API_STANDARDS.md](07-api/API_STANDARDS.md) |  |
| `docs/cloudinary_configuration.md` | Cloudinary Configuration | DevOps | 70 | Verified | Duplicate | Merge | [DEPLOYMENT_GUIDE.md](11-devops/DEPLOYMENT_GUIDE.md) |  |
| `docs/csv_import_order.md` | AVN Nexora — Ordered CSV Import Guide | Operations | 85 | Partially verified | Current | Move | [CATALOGUE_IMPORT_GUIDE.md](12-operations/CATALOGUE_IMPORT_GUIDE.md) |  |
| `docs/custom_print_pricing.md` | Custom 3D Printing Pricing | Pricing | 35 | Partially verified | Incomplete | Merge | [pricing.md](04-modules/modules/pricing.md) |  |
| `docs/design_system.md` | Storefront design system | UI | 90 | Verified | Current | Move | [DESIGN_SYSTEM.md](08-ui-ux/DESIGN_SYSTEM.md) |  |
| `docs/frontend_component_catalog.md` | Storefront component catalog | UI | 85 | Verified | Current | Merge | [DESIGN_SYSTEM.md](08-ui-ux/DESIGN_SYSTEM.md) |  |
| `docs/gst_admin_guide.md` | GST Admin Guide | Tax | 35 | Partially verified | Incomplete | Merge | [ADMINISTRATION_GUIDE.md](12-operations/ADMINISTRATION_GUIDE.md) |  |
| `docs/gst_calculation_engine.md` | GST Calculation Engine | Tax | 55 | Partially verified | Incomplete | Merge | [tax.md](04-modules/modules/tax.md) |  |
| `docs/gst_hsn_sac_master.md` | HSN & SAC Master Management | Tax | 40 | Partially verified | Incomplete | Merge | [tax.md](04-modules/modules/tax.md) |  |
| `docs/gst_implementation_tracker.md` | GST Implementation Tracker | Tax | 30 | Unverified | Outdated | Archive | [tax.md](04-modules/modules/tax.md) |  |
| `docs/gst_import_export_guide.md` | GST Import & Export Guide | Tax | 50 | Partially verified | Duplicate | Merge | [CATALOGUE_IMPORT_GUIDE.md](12-operations/CATALOGUE_IMPORT_GUIDE.md) |  |
| `docs/gst_invoice_guide.md` | GST Invoice Guide | Tax | 30 | Partially verified | Incomplete | Merge | [invoices.md](04-modules/modules/invoices.md) |  |
| `docs/gst_tax_api.md` | GST Tax REST APIs | Tax | 35 | Partially verified | Duplicate | Merge | [API_CATALOG.md](07-api/API_CATALOG.md) |  |
| `docs/gst_tax_architecture.md` | GST, HSN, SAC & Tax Architecture | Tax | 35 | Partially verified | Incomplete | Merge | [tax.md](04-modules/modules/tax.md) |  |
| `docs/gst_tax_data_model.md` | GST Tax Data Model | Tax | 40 | Partially verified | Duplicate | Merge | [tax.md](06-database/tables/tax.md) |  |
| `docs/gst_testing.md` | GST Testing | Tax | 25 | Unverified | Incomplete | Archive | [TEST_CASES.md](10-testing/TEST_CASES.md) |  |
| `docs/inventory_admin_guide.md` | Inventory Admin Guide | Inventory | 35 | Partially verified | Outdated | Merge | [ADMINISTRATION_GUIDE.md](12-operations/ADMINISTRATION_GUIDE.md) |  |
| `docs/inventory_api.md` | Inventory & Procurement API Reference | Inventory | 45 | Partially verified | Duplicate | Merge | [API_CATALOG.md](07-api/API_CATALOG.md) |  |
| `docs/inventory_architecture.md` | Inventory & Procurement Architecture | Inventory | 35 | Partially verified | Outdated | Merge | [inventory.md](04-modules/modules/inventory.md) | Described the old double stock system |
| `docs/inventory_data_model.md` | Inventory Data Model | Inventory | 40 | Partially verified | Outdated | Merge | [inventory.md](06-database/tables/inventory.md) | Counted 18 models |
| `docs/inventory_implementation_tracker.md` | Inventory, Warehouse & Procurement Implementation Tracker | Inventory | 30 | Unverified | Outdated | Archive | [inventory.md](04-modules/modules/inventory.md) |  |
| `docs/inventory_import_export.md` | Inventory CSV Import & Export Guide | Inventory | 60 | Partially verified | Duplicate | Merge | [CATALOGUE_IMPORT_GUIDE.md](12-operations/CATALOGUE_IMPORT_GUIDE.md) |  |
| `docs/inventory_ledger.md` | Inventory Ledger (`InventoryMovement`) | Inventory | 65 | Partially verified | Incomplete | Merge | [inventory.md](04-modules/modules/inventory.md) |  |
| `docs/inventory_testing.md` | Inventory & Procurement Testing Guide | Inventory | 35 | Unverified | Outdated | Archive | [TEST_CASES.md](10-testing/TEST_CASES.md) |  |
| `docs/media_admin_guide.md` | Pictures: admin guide | Media | 55 | Partially verified | Incomplete | Merge | [ADMINISTRATION_GUIDE.md](12-operations/ADMINISTRATION_GUIDE.md) |  |
| `docs/media_api.md` | Media Master REST API Reference | Media | 45 | Partially verified | Duplicate | Merge | [API_CATALOG.md](07-api/API_CATALOG.md) | The API is hidden |
| `docs/media_architecture.md` | Pictures: architecture | Media | 60 | Partially verified | Incomplete | Merge | [media_master.md](04-modules/modules/media_master.md) |  |
| `docs/media_data_model.md` | Media data model | Media | 40 | Partially verified | Duplicate | Merge | [media_master.md](06-database/tables/media_master.md) |  |
| `docs/media_folder_structure.md` | Media Folder Structure | Media | 60 | Partially verified | Incomplete | Merge | [DEPLOYMENT_GUIDE.md](11-devops/DEPLOYMENT_GUIDE.md) |  |
| `docs/media_image_standards.md` | Media Image & Transformation Standards | Media | 75 | Verified | Current | Merge | [media_master.md](04-modules/modules/media_master.md) |  |
| `docs/media_implementation_tracker.md` | Cloudinary Media Master Implementation Tracker | Media | 30 | Unverified | Outdated | Archive | [media_master.md](04-modules/modules/media_master.md) |  |
| `docs/media_import_export.md` | Media CSV import and export | Media | 50 | Partially verified | Duplicate | Merge | [CATALOGUE_IMPORT_GUIDE.md](12-operations/CATALOGUE_IMPORT_GUIDE.md) |  |
| `docs/media_security.md` | Media Security Controls | Media | 50 | Partially verified | Duplicate | Merge | [DATA_PROTECTION.md](09-security/DATA_PROTECTION.md) |  |
| `docs/media_testing.md` | Media Master Testing Guide | Media | 30 | Unverified | Incomplete | Archive | [TEST_CASES.md](10-testing/TEST_CASES.md) |  |
| `docs/pricing_admin_guide.md` | Pricing Admin Guide | Pricing | 35 | Partially verified | Incomplete | Merge | [ADMINISTRATION_GUIDE.md](12-operations/ADMINISTRATION_GUIDE.md) |  |
| `docs/pricing_api.md` | Pricing REST APIs | Pricing | 45 | Partially verified | Duplicate | Merge | [API_CATALOG.md](07-api/API_CATALOG.md) |  |
| `docs/pricing_architecture.md` | Pricing Architecture | Pricing | 30 | Partially verified | Incomplete | Merge | [pricing.md](04-modules/modules/pricing.md) |  |
| `docs/pricing_data_model.md` | Pricing Data Model | Pricing | 40 | Partially verified | Duplicate | Merge | [pricing.md](06-database/tables/pricing.md) |  |
| `docs/pricing_engine.md` | Pricing Resolution Engine | Pricing | 60 | Partially verified | Incomplete | Merge | [pricing.md](04-modules/modules/pricing.md) | Did not say that the checkout does not use it |
| `docs/pricing_implementation_tracker.md` | Pricing Implementation Tracker | Pricing | 30 | Unverified | Outdated | Archive | [pricing.md](04-modules/modules/pricing.md) |  |
| `docs/pricing_import_export.md` | Pricing CSV Import & Export Guide | Pricing | 50 | Partially verified | Duplicate | Merge | [CATALOGUE_IMPORT_GUIDE.md](12-operations/CATALOGUE_IMPORT_GUIDE.md) |  |
| `docs/pricing_testing.md` | Pricing Testing | Pricing | 30 | Unverified | Incomplete | Archive | [TEST_CASES.md](10-testing/TEST_CASES.md) |  |
| `docs/procurement_management.md` | Procurement Management | Inventory | 50 | Partially verified | Partly outdated | Merge | [inventory.md](04-modules/modules/inventory.md) | Receiving goods has no screen |
| `docs/product_attribute_admin_guide.md` | Dynamic Product Attribute Admin Guide | Catalogue | 40 | Partially verified | Incomplete | Merge | [ADMINISTRATION_GUIDE.md](12-operations/ADMINISTRATION_GUIDE.md) |  |
| `docs/product_attribute_api_contracts.md` | Dynamic Product Attribute API Contracts | Catalogue | 45 | Partially verified | Duplicate | Merge | [API_CATALOG.md](07-api/API_CATALOG.md) |  |
| `docs/product_attribute_architecture.md` | Dynamic Product Attribute Architecture | Catalogue | 45 | Partially verified | Incomplete | Merge | [catalog.md](04-modules/modules/catalog.md) |  |
| `docs/product_attribute_code_audit.md` | Dynamic Product Attribute Code Audit | Catalogue | 35 | Unverified | Historical | Archive | [catalog.md](04-modules/modules/catalog.md) |  |
| `docs/product_attribute_import_guide.md` | Dynamic Product Attribute CSV Import & Export Guide | Catalogue | 60 | Partially verified | Duplicate | Merge | [CATALOGUE_IMPORT_GUIDE.md](12-operations/CATALOGUE_IMPORT_GUIDE.md) |  |
| `docs/product_attribute_model_schema.md` | Dynamic Product Attribute Model Schema | Catalogue | 45 | Partially verified | Duplicate | Merge | [catalog.md](06-database/tables/catalog.md) |  |
| `docs/product_attribute_test_plan.md` | Dynamic Product Attribute Test Plan | Catalogue | 30 | Unverified | Incomplete | Archive | [TEST_CASES.md](10-testing/TEST_CASES.md) |  |
| `docs/product_compatibility_admin_guide.md` | Product Compatibility Admin Guide | Catalogue | 35 | Partially verified | Incomplete | Merge | [ADMINISTRATION_GUIDE.md](12-operations/ADMINISTRATION_GUIDE.md) |  |
| `docs/product_compatibility_api.md` | Product Compatibility REST APIs | Catalogue | 45 | Partially verified | Duplicate | Merge | [API_CATALOG.md](07-api/API_CATALOG.md) |  |
| `docs/product_compatibility_architecture.md` | Product Compatibility Architecture | Catalogue | 50 | Partially verified | Incomplete | Merge | [catalog.md](04-modules/modules/catalog.md) |  |
| `docs/product_compatibility_data_model.md` | Product Compatibility Data Model | Catalogue | 45 | Partially verified | Duplicate | Merge | [catalog.md](06-database/tables/catalog.md) |  |
| `docs/product_compatibility_implementation_tracker.md` | Product Compatibility Implementation Tracker | Catalogue | 30 | Unverified | Outdated | Archive | [catalog.md](04-modules/modules/catalog.md) |  |
| `docs/product_compatibility_import_guide.md` | Product Compatibility CSV Import & Export Guide | Catalogue | 55 | Partially verified | Duplicate | Merge | [CATALOGUE_IMPORT_GUIDE.md](12-operations/CATALOGUE_IMPORT_GUIDE.md) |  |
| `docs/product_compatibility_rule_engine.md` | Compatibility Rule Engine | Catalogue | 72 | Partially verified | Current | Merge | [catalog.md](04-modules/modules/catalog.md) |  |
| `docs/product_compatibility_testing.md` | Product Compatibility Testing | Catalogue | 30 | Unverified | Incomplete | Archive | [TEST_CASES.md](10-testing/TEST_CASES.md) |  |
| `docs/stock_reservation.md` | Stock Reservation & Checkout | Inventory | 72 | Partially verified | Partly outdated | Merge | [inventory.md](04-modules/modules/inventory.md) | Formula left out damaged and quarantined goods |
| `docs/storefront_architecture.md` | Storefront architecture | UI | 50 | Partially verified | Incomplete | Merge | [storefront.md](04-modules/modules/storefront.md) |  |
| `docs/ui_ux_audit.md` | AVN Nexora storefront audit | UI | 60 | Partially verified | Historical | Archive | [UI_UX_OVERVIEW.md](08-ui-ux/UI_UX_OVERVIEW.md) | Its findings have been solved since |
| `docs/ui_ux_implementation_tracker.md` | Storefront implementation tracker | UI | 50 | Unverified | Historical | Archive | [UI_UX_OVERVIEW.md](08-ui-ux/UI_UX_OVERVIEW.md) |  |
| `docs/wagtail_cms_guide.md` | Wagtail storefront editing | Content | 60 | Partially verified | Current | Merge | [ADMINISTRATION_GUIDE.md](12-operations/ADMINISTRATION_GUIDE.md) |  |
| `docs/warehouse_management.md` | Warehouse Management | Inventory | 60 | Partially verified | Incomplete | Merge | [inventory.md](04-modules/modules/inventory.md) |  |

## Inventory: other places

| File path | Title | Category | Score | Accuracy | Status | Action | Remark |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `README.md` | AVN Nexora | Entry | 70 | Verified | Partly outdated | Update | New links; Node.js 22 |
| `frontend/AGENTS.md` | Next.js note | Tool | — | — | Current | Keep | Written by Next.js |
| `docs/f3_baseline/lighthouse_table.md` | Lighthouse results | Evidence | 75 | Unverified | Historical | Keep | Measured 2026-12-11 |
| `docs/f4_evidence/rollback_rehearsal.md` | Schema rollback | Evidence | 80 | Unverified | Historical | Keep | Measured 2026-12-11 |
| `docs/archive/2026-12-11/README.md` | Archive list | History | 75 | Verified | Current | Keep | |
| `docs/archive/2026-12-11/root/` (17 files) | Audits and guides before F4 | History | 30 | Unverified | Outdated | Keep in archive | Contain claims such as "launch GO" without proof |
| `docs/archive/2026-12-11/docs/` (15 files) | Guides before F4 | History | 35 | Unverified | Outdated | Keep in archive | Same |
| `frontend/test-results/*/error-context.md` (6 files) | Output of failed browser tests | Tool output | 0 | — | Wrong place | Not touched | Tracked by mistake, already deleted on this computer by somebody; see [PROD-098](PRODUCTION_LAUNCH_BLOCKERS.md#prod-098) |
| `backend/.pytest_cache/README.md` | pytest cache | Tool output | — | — | — | Not touched | Not in git |

## Where documents and code disagreed

| Statement | Truth in the code | Done |
| --- | --- | --- |
| 3D files up to 50 MB (deployment guide, comment in `frontend/next.config.ts`) | 10 MB | Documents corrected; the comment is [technical debt](13-project-management/TECHNICAL_DEBT.md) |
| Emails are lost without Redis, and tried 3 times | Order emails are saved and tried for two days; others are not | Corrected |
| Two stock systems are kept equal | One system since F1 | Corrected |
| Available stock without damaged goods and quarantine | Both are subtracted | Corrected |
| Routes `/api/v1/categories/` and `/api/v1/products/` | `/api/v1/catalog/…` | Corrected |
| 11 roles | 12 | Corrected |
| Staff use pages of the shop for everything | Owner decided for Django admin; most roles cannot open it | [PROD-080](PRODUCTION_LAUNCH_BLOCKERS.md#prod-080) |
| Price lists and tax records decide the price | The checkout uses the variant | [PROD-093](PRODUCTION_LAUNCH_BLOCKERS.md#prod-093) |
| A second person approves stock changes | The same person can | [PROD-104](PRODUCTION_LAUNCH_BLOCKERS.md#prod-104) |
| L-15, L-49 and L-52 are open | Fixed | Corrected |
| The database diagrams can be seen | Mermaid refused all 7 | Generator corrected |
| Cookies are `Lax` | `None` by default in production | [PROD-102](PRODUCTION_LAUNCH_BLOCKERS.md#prod-102) |

## Found in the code during the review

Proved with a test: PROD-080, PROD-082, PROD-083, PROD-092. Found by reading: PROD-081, PROD-084, PROD-085, PROD-091, PROD-093 to PROD-100, PROD-102 to PROD-105 and PROD-108 to PROD-111. All are in the [launch blockers](PRODUCTION_LAUNCH_BLOCKERS.md).

## Requirements without code or test

The [traceability matrix](02-product/REQUIREMENTS_TRACEABILITY_MATRIX.md) lists them. 61 functional requirements: 47 implemented, 12 partially, 2 not.

## Different from the requested structure

| Added or changed | Why |
| --- | --- |
| `REQUIREMENTS_TRACEABILITY_MATRIX.md` in `02-product` | Requested, without a place |
| `SECURITY_FINDINGS.md` | Keeps the numbered findings and written exceptions |
| `PRODUCTION_RENDER.md`, `STAGING_RENDER.md` | Step-by-step instructions that are used with the host |
| `TEST_RUN_HISTORY.md` | Keeps the results apart from the guide |
| `CATALOGUE_IMPORT_GUIDE.md` | Long guide for a separate task |
| `06-database/tables/` | 152 tables do not fit on one page |
| Pointers at 11 old addresses | Code comments, CI and settings name them, and the code was not to be changed |

## Progress

| Stage | State |
| --- | --- |
| 1 Find everything | Done |
| 2 Review documents | Done |
| 3 Analyse the application | Done |
| 4 Business and product | Done |
| 5 Architecture | Done |
| 6 Modules | Done |
| 7 Processes | Done |
| 8 Database | Done |
| 9 API | Done |
| 10 Screens, security, testing | Done |
| 11 Building, operations, project, compliance | Done |
| 12 Launch blockers and traceability | Done |
| 13 Archive, links, pointers | Done |
| 14 Validation | Done; results below |

## Validation

Run on 2026-12-17 in `backend`:

| Check | Result |
| --- | --- |
| `python scripts/validate_docs.py`: links, headings, diagrams, numbers, file paths, secrets, index, blocker counts | 0 problems. A test page with 8 planted faults gave 8 messages |
| `python scripts/generate_api_docs.py --check` | 31 pages up to date |
| `python scripts/generate_reference_docs.py --check` | 61 pages up to date |
| `python scripts/generate_erd.py --check` | Up to date |

Diagrams are checked for type and structure by the script. All 56 were also drawn with Mermaid 11 in a browser, without an error. That showed an old fault: the 7 database diagrams had never been drawn, because `fk` is a reserved word. The generator is fixed, and the script now finds this.

Also run: ruff, formatting of the new scripts and mypy (445 files) without findings; 618 backend tests that read documents, scripts or routes passed. Earlier test results of the same day are in the [test run history](10-testing/TEST_RUN_HISTORY.md).

CI runs these checks on every push (step *Documentation is current and consistent* in `.github/workflows/ci.yml`). They passed on GitHub in run [50052152547](https://github.com/Anugula98/avn-nexora/actions/runs/50052152547).

## Not done, or not certain

- **Not seen:** Render, Neon, Cloudinary, Razorpay and Delhivery. Statements about them come from earlier records.
- **Not run:** load tests. Browser tests and the production build ran in CI only.
- **People:** business goals, personas and responsible roles are drawn from the product and the owner's notes. The owner should confirm them.
- **Law:** compliance documents are a starting point for professionals.
- **Examples in the API pages** are made from the schema, not recorded from a running server.
