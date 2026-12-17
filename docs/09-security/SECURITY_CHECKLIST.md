# Security checklist

Tick these on the real production server before launch, and again after larger changes. Results go to the [launch blockers](../PRODUCTION_LAUNCH_BLOCKERS.md).

## Before launch

- [ ] `python manage.py check --deploy` shows nothing
- [ ] No `ALLOW_…` switch, `DELHIVERY_TEST_MODE` or `EMAIL_BACKEND` is set
- [ ] Razorpay live keys; the webhook has its own secret
- [ ] The old Razorpay test key was replaced
- [ ] Scanner finds the test pattern (command in [production on Render](../11-devops/PRODUCTION_RENDER.md))
- [ ] Two sign-ins from different networks show the right addresses in the audit log
- [ ] The staging and production databases, Cloudinary folders and keys are different
- [ ] Each staff member has an own account with a role; nobody shares the superuser
- [ ] Two-step login works for each staff member
- [ ] `/metrics` answers 404 or asks for the token; `/api/docs/` is hidden
- [ ] A stranger gets 404 for another person's order and file
- [ ] The owner approved the [written exceptions](SECURITY_FINDINGS.md)
- [ ] Error reports arrive at Sentry and contain no personal data

## Monthly

- [ ] CI is green, including the audits and the image scan
- [ ] Written exceptions reviewed
- [ ] Staff accounts of people who left are switched off
- [ ] Failed sign-ins in the audit log looked at

## Yearly

- [ ] Keys replaced
- [ ] [Threat model](THREAT_MODEL.md) reviewed
- [ ] Restore of a backup tested
