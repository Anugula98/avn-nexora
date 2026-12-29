# Accounts and access

`accounts` · Implemented

## Business purpose

Customers and staff sign in, manage their profile and get their role.

## Design

A custom user model with the email address as login name, Django sessions, role groups and time-based one-time codes. Role groups and the 13 named permissions are defined in `accounts/rbac.py`.

## Features

- Sign-up with a confirmation email
- Sign-in
- Password reset
- Two-step login
- Profile
- Saved addresses
- Download of personal data, and deletion of the account, on `/account`
- 12 roles
- Staff accounts

## Rules

- An account can sign in only after its email address is confirmed ([BR-R01](../../01-business/BUSINESS_RULES.md)).
- Staff who handle money or customer data must use two-step login ([BR-R02](../../01-business/BUSINESS_RULES.md)).
- A one-time code works once.
- Password reset and "send again" answer the same for known and unknown addresses.

## Screens

Shop: `/login`, `/register`, `/verify-email`, `/forgot-password`, `/reset-password`, `/account`. Django admin: *Users*, *Addresses*.

## Permissions

`accounts.manage_user` for staff accounts. Every signed-in user manages their own profile and addresses.

## Processes

[PROC-001](../../05-processes/PROCESS_CATALOG.md), [PROC-002](../../05-processes/PROCESS_CATALOG.md), [PROC-003](../../05-processes/PROCESS_CATALOG.md)

## Integrations

SMTP for the confirmation and reset emails. An authenticator app for one-time codes.

## Testing

Sign-up, sign-in, email confirmation, code reuse, two-step for staff, forged login requests and the role matrix.

## Known limitations

- Deleting an account keeps quotes, support messages and uploaded 3D files; staff accounts are closed by an admin.
- Role groups hold our named permissions and the Django admin permissions of `ROLE_ADMIN_ACCESS` in `rbac.py`, without delete; every `migrate` sets them back to the code ([PROD-080](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-080)).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-003 | [`accounts.User`](../../06-database/tables/accounts.md#db-003--accountsuser) | Every person who signs in: customers and staff |
| DB-004 | [`accounts.Address`](../../06-database/tables/accounts.md#db-004--accountsaddress) | A customer's saved delivery addresses |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `view_only_models` | `accounts/rbac.py` | VIEW_ONLY_MODELS plus every table that inventory has frozen. |
| `user_requires_mfa` | `accounts/rbac.py` | Return True if user holds a staff role that handles money or customer data. |
| `ensure_rbac_groups` | `accounts/rbac.py` | Create every role and give it exactly the permissions this file defines. |
| `role_group` | `accounts/rbac.py` | The group of a role, creating the roles first if they do not exist yet. |
| `has_permission` | `accounts/rbac.py` | Check whether a user holds an explicit named permission. Default deny if unset. |
| `generate_email_verification_token` | `accounts/services.py` | — |
| `resend_verification_email` | `accounts/services.py` | Send the link again if this address has an account that still waits for it. |
| `register_user` | `accounts/services.py` | Register a new Customer user, send verification email, and record audit log. |
| `verify_email_token` | `accounts/services.py` | Verify signed email token and mark the user as email-verified. |
| `authenticate_and_login` | `accounts/services.py` | Authenticate user credentials, enforce verification & optional TOTP MFA, and log in. |
| `logout_user` | `accounts/services.py` | Record logout audit event and clear the session. |
| `update_profile` | `accounts/services.py` | Update user profile fields and record old/new audit snapshot. |
| `request_password_reset` | `accounts/services.py` | Send password reset email if the user exists. |
| `confirm_password_reset` | `accounts/services.py` | Validate reset token and update user password. |
| `use_totp_code` | `accounts/services.py` | Accept a code once. The code before and after the current one allow for clock drift. |
| `setup_mfa` | `accounts/services.py` | Generate a new TOTP secret and provisioning URI for the user. |
| `totp_app_link` | `accounts/services.py` | — |
| `finish_two_step_login` | `accounts/services.py` | The second step after a password. ``new_secret`` sets two-step login up with this code. |
| `reset_mfa` | `accounts/services.py` | Turn two-step login off, for someone who lost their phone (server command only). |
| `enable_mfa` | `accounts/services.py` | Verify TOTP code and enable MFA for the user. |
| `disable_mfa` | `accounts/services.py` | Verify TOTP code and disable MFA for the user. |
| `save_address` | `accounts/services.py` | Add an address and return (address, created). An exact duplicate is returned, not repeated. |
| `update_address` | `accounts/services.py` | Change an address. The default can only move to another address, not be switched off. |
| `remember_delivery_address` | `accounts/services.py` | Save the address of a placed order, when the customer asked for it. |
| `delete_address` | `accounts/services.py` | — |
| `admin_create_user` | `accounts/services.py` | Create a user via admin endpoint with RBAC role assignment and audit log. |
| `admin_update_user` | `accounts/services.py` | Update a user via admin endpoint and record old/new audit values. |
| `get_role_emails` | `accounts/services.py` | Return active user emails belonging to an RBAC role. |
| `export_user_data` | `accounts/services.py` | Export personal and transactional data held for a customer account (PROD-091). |
| `request_account_deletion` | `accounts/services.py` | Anonymize a customer account and remove non-statutory PII while retaining orders/invoices. |
| `needs_two_step` | `accounts/two_step.py` | — |
| `mark_done` | `accounts/two_step.py` | — |
| `password_accepted` | `accounts/two_step.py` | Runs on every login. The shop's login checks the code itself and then calls mark_done. |
| `two_step_view` | `accounts/two_step.py` | Enter the code or, on the first login, set up the authenticator app. |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-001](../../07-api/api-modules/audit-logs.md#api-001--get-apiv1adminaudit-logs) | GET `/api/v1/admin/audit-logs/` | Staff: `accounts.view_auditlog` |
| [API-002](../../07-api/api-modules/auth.md#api-002--get-apiv1authaddresses) | GET `/api/v1/auth/addresses/` | Signed in |
| [API-003](../../07-api/api-modules/auth.md#api-003--post-apiv1authaddresses) | POST `/api/v1/auth/addresses/` | Signed in |
| [API-004](../../07-api/api-modules/auth.md#api-004--patch-apiv1authaddressesintaddress_id) | PATCH `/api/v1/auth/addresses/<int:address_id>/` | Signed in |
| [API-005](../../07-api/api-modules/auth.md#api-005--delete-apiv1authaddressesintaddress_id) | DELETE `/api/v1/auth/addresses/<int:address_id>/` | Signed in |
| [API-006](../../07-api/api-modules/auth.md#api-006--get-apiv1authcsrf) | GET `/api/v1/auth/csrf/` | Public |
| [API-007](../../07-api/api-modules/auth.md#api-007--post-apiv1authlogin) | POST `/api/v1/auth/login/` | Public |
| [API-008](../../07-api/api-modules/auth.md#api-008--post-apiv1authlogout) | POST `/api/v1/auth/logout/` | Signed in |
| [API-009](../../07-api/api-modules/auth.md#api-009--get-apiv1authme) | GET `/api/v1/auth/me/` | Signed in |
| [API-010](../../07-api/api-modules/auth.md#api-010--patch-apiv1authme) | PATCH `/api/v1/auth/me/` | Signed in |
| [API-360](../../07-api/api-modules/auth.md#api-360--post-apiv1authmedelete) | POST `/api/v1/auth/me/delete/` | Signed in |
| [API-361](../../07-api/api-modules/auth.md#api-361--get-apiv1authmeexport) | GET `/api/v1/auth/me/export/` | Signed in |
| [API-011](../../07-api/api-modules/auth.md#api-011--post-apiv1authmfadisable) | POST `/api/v1/auth/mfa/disable/` | Signed in |
| [API-012](../../07-api/api-modules/auth.md#api-012--post-apiv1authmfaenable) | POST `/api/v1/auth/mfa/enable/` | Signed in |
| [API-013](../../07-api/api-modules/auth.md#api-013--post-apiv1authmfasetup) | POST `/api/v1/auth/mfa/setup/` | Signed in |
| [API-014](../../07-api/api-modules/auth.md#api-014--post-apiv1authpassword-reset) | POST `/api/v1/auth/password-reset/` | Public |
| [API-015](../../07-api/api-modules/auth.md#api-015--post-apiv1authpassword-resetconfirm) | POST `/api/v1/auth/password-reset/confirm/` | Public |
| [API-016](../../07-api/api-modules/auth.md#api-016--post-apiv1authregister) | POST `/api/v1/auth/register/` | Public |
| [API-017](../../07-api/api-modules/auth.md#api-017--post-apiv1authverify-email) | POST `/api/v1/auth/verify-email/` | Public |
| [API-018](../../07-api/api-modules/auth.md#api-018--post-apiv1authverify-emailresend) | POST `/api/v1/auth/verify-email/resend/` | Public |
| [API-149](../../07-api/api-modules/flags.md#api-149--get-apiv1adminflags) | GET `/api/v1/admin/flags/` | Staff: `accounts.manage_featureflag` |
| [API-150](../../07-api/api-modules/flags.md#api-150--patch-apiv1adminflags) | PATCH `/api/v1/admin/flags/` | Staff: `accounts.manage_featureflag` |
| [API-345](../../07-api/api-modules/users.md#api-345--get-apiv1adminusers) | GET `/api/v1/admin/users/` | Staff: `accounts.manage_user` |
| [API-346](../../07-api/api-modules/users.md#api-346--post-apiv1adminusers) | POST `/api/v1/admin/users/` | Staff: `accounts.manage_user` |
| [API-347](../../07-api/api-modules/users.md#api-347--get-apiv1adminusersintuser_id) | GET `/api/v1/admin/users/<int:user_id>/` | Staff: `accounts.manage_user` |
| [API-348](../../07-api/api-modules/users.md#api-348--patch-apiv1adminusersintuser_id) | PATCH `/api/v1/admin/users/<int:user_id>/` | Staff: `accounts.manage_user` |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| users | — |
| addresses | — |

### Commands

`python manage.py reset_two_step`.

### Dependencies and tests

- **Uses:** [audit](audit.md), [cart](cart.md), [catalog](catalog.md), [common](common.md), [invoices](invoices.md), [notifications](notifications.md), [orders](orders.md), [printing](printing.md), [quotations](quotations.md), [reviews](reviews.md), [support](support.md)
- **Used by:** [accounting](accounting.md), [b2b](b2b.md), [catalog](catalog.md), [checkout](checkout.md), [cms](cms.md), [common](common.md), [editorial](editorial.md), [inventory](inventory.md), [invoices](invoices.md), [labelprint](labelprint.md), [labels](labels.md), [manufacturing](manufacturing.md), [media_master](media_master.md), [notifications](notifications.md), [orders](orders.md), [payments](payments.md), [pricing](pricing.md), [printing](printing.md), [promotions](promotions.md), [quotations](quotations.md), [returns](returns.md), [shipping](shipping.md), [support](support.md), [tax](tax.md)
- **Tests** in `backend/accounts/tests/`: `test_accounts.py`, `test_admin_rbac.py`, `test_login_csrf.py`, `test_privacy_export_delete.py`, `test_resend_verification.py`, `test_saved_addresses.py`, `test_security_owasp_phase6b.py`, `test_totp_single_use.py`, `test_two_step_staff.py`

<!-- generated:end -->
