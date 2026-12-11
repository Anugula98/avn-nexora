# Archived documents (2026-12-11, F4 consolidation)

These files were moved here, not deleted, when `docs/` became the single source of truth.
They are kept for history. **Do not treat anything in them as current or verified.** Many
contain status claims ("8/8 PASS", "deployment ready", "launch GO") that were never backed by
a recorded test run; where a claim mattered, it was re-checked in F1–F4 and the result is in
the current document named below.

Links inside these files point to their old locations and may be broken.

## From the repository root (`root/`)

| File | What it was | Superseded by |
|---|---|---|
| `AUDIT_PART_B_EXECUTIVE_SUMMARY.md` | Summary of an earlier production-readiness audit | `docs/PRODUCTION_READINESS.md`, `docs/LAUNCH_GATE.md` |
| `PRODUCTION_READINESS_AUDIT_PART_B.md` | Full text of that audit (config, permissions, payments, uploads, GST, logging, Docker, scans) | `docs/SECURITY.md` (F4 security pass), `docs/PRODUCTION_READINESS.md` |
| `QUICK_REFERENCE_DASHBOARD.md` | Pass/fail dashboard for the same audit | `docs/PRODUCTION_READINESS.md` |
| `README_AUDIT_INDEX.md` | Index of the audit files | this note |
| `PRODUCTION_LAUNCH_CHECKLIST.md` | Earlier launch checklist | `docs/LAUNCH_GATE.md` |
| `STOREFRONT_LAUNCH_VALIDATION.md` | Storefront test and launch report | `docs/TESTING.md`, `docs/F3_REPORT.md` |
| `RAZORPAY_DELHIVERY_SETUP.md` | Local setup notes for Razorpay and Delhivery | `docs/INTEGRATIONS.md` (variables checked against the code) |
| `CLOUDINARY_AUDIT_*.md` (5 files), `CLOUDINARY_INTEGRATION_AUDIT.md`, `CLOUDINARY_IMPLEMENTATION_SUMMARY.md`, `COMPLETE_SOLUTION_GUIDE.md`, `SESSION_CHECKPOINT_CLOUDINARY_COMPLETE.md` | Cloudinary media audit, fix notes and session log | `docs/cloudinary_configuration.md`, `docs/INTEGRATIONS.md` |
| `github.md` | How to push and the `workflow` token scope | `docs/DEPLOYMENT.md` ("Repository and CI") |

## From `docs/` (`docs/`)

| File | Superseded by |
|---|---|
| `PRODUCTION_DEPLOYMENT.md`, `RENDER_DEPLOYMENT.md`, `LOCAL_DEPLOYMENT.md`, `deployment_guide.md` | `docs/DEPLOYMENT.md` |
| `LOCAL_TESTING_GUIDE.md`, `QUICK_TESTING_REFERENCE.md`, `testing_report.md` | `docs/TESTING.md` |
| `PROVIDER_CONFIGURATION_SUMMARY.md` | `docs/INTEGRATIONS.md` |
| `cloudinary-integration.md`, `cloudinary_integration.md`, `CLOUDINARY_QUICK_REFERENCE.md`, `media-integration-audit.md` | `docs/cloudinary_configuration.md` |
| `security_review.md` | `docs/SECURITY.md` |
| `performance_report.md` | `docs/PERFORMANCE.md`, `docs/F3_REPORT.md` |
| `accessibility_report.md` | `docs/TESTING.md` (axe and Lighthouse results) |

The four large deployment guides contain step-by-step platform instructions (Render, Docker,
local) that were **not re-verified** in F4. If you need a step from them, check it against
`backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose*.yml` and `.github/workflows/ci.yml`
first.
