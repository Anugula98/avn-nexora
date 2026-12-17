> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Product Compatibility Testing

Automated tests in `backend/catalog/tests/test_compatibility.py` cover:
- Self-reference & duplicate constraint enforcement (`ProductCompatibility`, `VariantCompatibility`)
- Directional vs symmetric relationship resolution
- Priority order: verified variant incompatibility > verified variant compatibility > verified product incompatibility > verified product compatibility > rules > unknown
- Missing attribute `unknown` fallback and safety negative-rule override
- Safe rule condition validation (invalid operator rejection)
- `import_compatibility_csv` `--dry-run`, idempotency, unverified non-activation, and rollback on error
- Public APIs & RBAC Admin verification endpoints with `AuditLog` tracking
