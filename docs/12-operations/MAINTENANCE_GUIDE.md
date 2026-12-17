# Maintenance guide

Work that keeps the system healthy.

| What | How often | How |
| --- | --- | --- |
| Library updates | Monthly; at once for a security hole | Change `backend/pyproject.toml` or `frontend/package.json`, run all tests, release |
| Base images | Monthly | Build again. CI scans them and fails on holes with a fix |
| Django, Wagtail, Next.js, PostgreSQL main versions | Yearly | On a branch, with a test on a copy of the data |
| Delete old feature flags and code | Each quarter | Owner decides |
| Restore test | Each quarter | `scripts/ops/restore_drill.py`, or a Neon branch |
| Keys | Yearly, and when somebody leaves | Replace at the provider, then in Render |
| Size of the database | Monthly | Neon. Events, carts and checkout sessions are never deleted today ([PROD-095](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-095)) |
| Cloudinary space | Monthly | Cloudinary |
| Documents | With every change | `python scripts/validate_docs.py` in `backend`; rules in the [documentation standards](../DOCUMENTATION_STANDARDS.md) |
| GST rates and HSN codes | When the law changes | New rows with a start date; ask the accountant |
| Financial year | 1 April | Invoice numbers start again by themselves; check the first one |

## Planned downtime

The shop has no maintenance page. Choose a quiet hour. Deploys of the API take some seconds, and most migrations need no stop. For longer work, put a notice into the announcement of the home page beforehand.
