# Disaster recovery

What to do when something large is lost. The backups themselves are described in [backup and recovery](BACKUP_AND_RECOVERY.md).

## Targets

At most 15 minutes of data lost, and the shop working again within 1 hour. **Not met today:** production and its backups do not exist yet ([PROD-008](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-008)).

## What to do

| Lost | Effect | Action |
| --- | --- | --- |
| API, shop or worker | Site down, or jobs wait | Render starts it again. Otherwise deploy the last good commit |
| Bad release | Errors | [Roll back](DEPLOYMENT_GUIDE.md#rollback) |
| Redis | Slow; waiting jobs lost | Make a new one. Periodic jobs catch up payments, invoices and emails |
| Database damaged or deleted | Everything stops | Restore the Neon project to a moment before the damage, check it, switch `DATABASE_URL` on the API and worker |
| Cloudinary account | Pictures and customer files gone | Restore Cloudinary's backup. Invoices are built again from the database |
| Whole Render region or account | Site down | Create the services again from `render.production.yaml` in another region or account; enter the settings again; change the DNS |
| Keys leaked | Misuse possible | Replace the key at the provider, then in Render; look at the audit log; inform the owner |
| Domain or DNS | Site not found | Fix it at the domain company; the Render addresses still work for staff |

## Order

1. Say who leads. Write down the time and what you see.
2. Stop more damage: turn off the worker if jobs make it worse.
3. Tell customers on the page or by email, if it lasts more than some minutes.
4. Restore. Check: `/readyz`, sign in, open a product, an old order and its invoice.
5. Compare payments with Razorpay for the lost time: `reconcile_payments` (see [operations](../12-operations/OPERATIONS_GUIDE.md)).
6. Write a short report: cause, effect, what changes. Was customer data seen by others? Then follow [data privacy](../14-compliance/DATA_PRIVACY.md#when-data-was-exposed).

## Needed before launch

- [ ] Point-in-time restore at Neon for at least 7 days, tried once
- [ ] Cloudinary backup on
- [ ] Settings of production kept in a password manager that two people can open
- [ ] Two people with access to Render, Neon, Cloudinary, Razorpay and the domain
- [x] An alert that reaches a person, proven 2026-12-29 ([PROD-011](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-011))
