# Security requirements

What must hold, and how each point is checked. Design: [security architecture](../03-architecture/SECURITY_ARCHITECTURE.md). Findings: [security findings](SECURITY_FINDINGS.md).

| ID | Requirement | State | Checked by |
| --- | --- | --- | --- |
| SEC-001 | Every staff route needs a named permission; a missing one refuses everybody | Implemented | `common/tests/test_permission_matrix.py` |
| SEC-002 | Nobody reads another customer's records | Implemented | `common/tests/test_access_by_role.py` |
| SEC-003 | Two-step login for staff roles with money or customer data; each code works once | Implemented | `accounts/tests/test_two_step_staff.py`, `accounts/tests/test_totp_single_use.py` |
| SEC-004 | Passwords have at least 10 characters and are not common | Implemented | Django validators |
| SEC-005 | Attempts at sign-in, sign-up and reset are limited per visitor; a forged address does not help | Implemented, not checked on Render | `common/tests/test_client_ip.py` |
| SEC-006 | Changes and sign-in need a CSRF token | Implemented | `accounts/tests/test_login_csrf.py` |
| SEC-007 | Payment messages are believed only with a valid signature, and processed once | Implemented | `payments/tests/test_webhook_idempotency.py` |
| SEC-008 | Card data never reaches our servers | Implemented: Razorpay's window | Design |
| SEC-009 | Uploads are checked for type, size and viruses before use | Implemented; no test with a real scanner | `printing/tests/test_printing_analysis.py` |
| SEC-010 | Customer files are private and opened only through short-lived links or with a login | Implemented | `common/tests/test_private_files.py` |
| SEC-011 | Only HTTPS in production, with HSTS and secure cookies | Implemented, not checked in production | `manage.py check --deploy` in CI |
| SEC-012 | No secret in the repository | One test key remains in the git history; its secret has expired since 2026-12-30 | [PROD-024](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-024) |
| SEC-013 | No personal data in error reports, metrics and events | Implemented | `common/tests/test_outages.py`, `events/tests/test_events.py` |
| SEC-014 | Important changes are in an audit log that nobody can edit | Implemented in the application | [Audit logging](AUDIT_LOGGING.md) |
| SEC-015 | No known hole with a fix in libraries or images | Checked in CI | `pip-audit`, `npm audit`, Trivy |
| SEC-016 | A company cannot set its own prices | Implemented | `common/tests/test_access_by_role.py` |
| SEC-017 | Money operations can be repeated without a second effect | Implemented | `payments/tests/`, `returns/tests/` |

SEC-001 to SEC-017 are requirements. The old finding numbers SEC-01 to SEC-05 (two digits) belong to an earlier review.
